# Day 6 Implementation Report: Voice Activity Detection (WebRTC VAD)

**Project:** NudiSetu  
**Date:** 2026-12-17  
**Milestone:** Milestone 6 — Voice Activity Detection (VAD) & Local STT Feasibility (Day 6)  
**Status:** VAD Implemented & Tested (140/140 Backend Pytest, 22/22 Frontend Vitest, Vite Build Clean)

---

## 1. Executive Summary

Day 6 upgrades the verified Day 5 real-time audio pipeline from raw PCM frame transport to **speech-activity-aware streaming** using lightweight, CPU-only **WebRTC VAD** (`webrtcvad-wheels==2.0.14.post1`).

The system now detects when an applicant starts and stops speaking (`SILENCE -> SPEECH -> SILENCE`) without adding neural runtime overhead or breaking the Day 5 canonical audio format (`16,000 Hz`, mono, `pcm_s16le`, `20 ms`, `320` samples, `640` PCM bytes + `8`-byte header).

---

## 2. VAD Selection & Comparison

| Dimension | `webrtcvad-wheels` (Selected) | Silero VAD (`silero-vad[onnx-cpu]`) |
| :--- | :--- | :--- |
| **Algorithm** | Classic C GMM-based WebRTC VAD | Deep Neural Network (CNN/RNN ONNX) |
| **Python 3.14 Windows x64 Wheel** | Yes (`2.0.14.post1-cp314-win_amd64`, 21 KB) | Yes via `onnxruntime` (`1.32.0`) |
| **Transitive Dependencies** | `0` extra packages | `onnxruntime`, `numpy`, `protobuf`, `flatbuffers` |
| **Frame Alignment** | Native `10 / 20 / 30 ms` at `16 kHz` (matches `20 ms` / `320` samples) | Expects `512`-sample (`32 ms`) chunks at `16 kHz` |
| **Runtime Memory / Latency** | `< 1 MB` incremental RAM, sub-millisecond CPU | ~tens of MB ONNX session, ~1 ms CPU |
| **Licence** | MIT | MIT |
| **Known Tradeoff** | Lower noise rejection than DNN VAD | Requires heavier ONNX runtime & re-chunking from `20 ms` |

**Decision:** `webrtcvad-wheels` was selected for Day 6 to preserve free RAM (`~1.2–1.8 GB` free on host) and match the exact `20 ms` (`640`-byte) Day 5 frame contract without introducing neural runtimes.

---

## 3. Architecture & State Machine (`src/nudisetu/audio/vad.py`)

### 3.1 Input Validation & Isolation
- `VoiceActivityDetector.process_pcm(pcm_data, sequence_number)` operates strictly on the parsed `640`-byte `AudioFrame.pcm_data` payload—**never** on the `8`-byte binary frame header.
- Any payload `!= 640` bytes raises `AudioFrameValidationError(ERR_INCORRECT_PAYLOAD_LENGTH)`.
- VAD identifies speech activity only; it does **not** perform language identification (Kannada vs English) or transcription.

### 3.2 `SILENCE -> SPEECH -> SILENCE` State Machine

```text
  [SILENCE] --(>= 3 positive in 5-frame rolling window)--> [SPEECH]  (emits 1x speech_started)
      ^                                                       |
      |                                                       v
      +-------(15 consecutive non-speech frames = 300ms)------+       (emits 1x speech_ended)
```

1. **Initial state:** `silence`.
2. **Rolling onset window (`vad_start_window_frames = 5`, `vad_start_threshold = 3`):** Emits exactly one `speech_started` transition when positive WebRTC decisions reach threshold, avoiding spurious click triggers.
3. **Speech active + hangover (`vad_end_silence_frames = 15` = `300 ms`):** Brief pauses shorter than `15` frames reset `silence_streak = 0` and keep `speech` active.
4. **End-of-speech:** After `15` consecutive non-speech frames, transitions back to `silence` and emits one `speech_ended` event reporting `speech_duration_ms`, `total_speech_duration_ms`, and `speech_segments_count` (excluding trailing hangover silence frames).
5. **Active-speech session stop:** `AudioSessionState.finalize_vad()` flushes a clean `speech_ended` event if the client stops while `speech` is active, then resets all windows and buffers.

### 3.3 Bounded Pre-Roll Buffer
- `VoiceActivityDetector` maintains a bounded `collections.deque(maxlen=vad_pre_roll_frames)` (default `5` frames = `100 ms` = `3,200` bytes) during `silence` for future Day 7 STT onset context.
- Cleared immediately on `speech_ended`, `finalize()`, `reset()`, and `AudioSessionState.stop()`. Zero audio is written to PostgreSQL or disk.

---

## 4. Configuration (`src/nudisetu/config.py`)

| Setting | Default | Constraints | Purpose |
| :--- | :--- | :--- | :--- |
| `vad_enabled` | `True` | `bool` | Enable/disable server-side VAD |
| `vad_aggressiveness` | `1` | `int`, `0..3` | WebRTC VAD mode (`0` permissive .. `3` aggressive) |
| `vad_start_window_frames` | `5` | `1..50` | Rolling onset window (`100 ms`) |
| `vad_start_threshold` | `3` | `1 <= threshold <= window` | Positive frames needed to enter `SPEECH` |
| `vad_end_silence_frames` | `15` | `1..150` | Consecutive silence frames for hangover (`300 ms`) |
| `vad_pre_roll_frames` | `5` | `0..25` | Bounded pre-roll buffer (`100 ms`) |

---

## 5. WebSocket Protocol & Frontend Integration

- `session_ready` includes `vad_enabled` and `vad_aggressiveness` (preserving full Day 5 compatibility).
- New server-to-client JSON control messages (`src/nudisetu/audio/schemas.py`):
  - `speech_started`: `{ type, session_id, sequence_number, event_index, timestamp }`
  - `speech_ended`: `{ type, session_id, sequence_number, event_index, speech_duration_ms, total_speech_duration_ms, speech_segments_count, timestamp }`
- Frontend ([vadEvents.ts](file:///c:/Dev/NudiSetu/frontend/src/audio/vadEvents.ts), [client.ts](file:///c:/Dev/NudiSetu/frontend/src/audio/client.ts), [App.tsx](file:///c:/Dev/NudiSetu/frontend/src/App.tsx)) validates VAD events via `parseVadServerEvent()`, tracks state (`Idle`, `Listening / Silence`, `Speech Detected`, `Speech Ended`), and displays segment count, total speech-active duration, aggressiveness mode, and an explicit stage bar distinguishing **Audio Received** → **Speech Detected** → **Speech Transcribed (Not enabled in Day 6)**.
- PostgreSQL `session_events` (`AUDIO_SESSION_STOPPED`) records only integer counters (`speech_segments_count`, `total_speech_duration_ms`) with `pii_redaction_verified = True`.
