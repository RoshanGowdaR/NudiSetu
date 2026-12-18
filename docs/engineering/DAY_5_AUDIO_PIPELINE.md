# Day 5 Implementation Report: Audio Pipeline & Browser Voice Simulator

**Project:** NudiSetu  
**Date:** 2026-12-17  
**Milestone:** Milestone 5 — Audio Pipeline & Browser Voice Simulator (Day 5)  
**Status:** Automated Tests & Live Browser Pipeline Verified (119/119 Backend Pytest, 18/18 Frontend Vitest, Vite Build Clean)

---

## 1. Executive Summary

Day 5 establishes the real-time browser-to-backend audio transport pipeline for NudiSetu:

`Browser Microphone -> AudioWorklet (Mono + Band-Limited 16 kHz Resampling + PCM S16LE + 320-Sample Framing) -> BackpressureFrameTransmitter -> WS /ws/audio -> FastAPI Gateway Validation -> Server Ack`

This milestone strictly isolates audio capture and binary transport verification without introducing STT, TTS, LLM, or telephony components.

---

## 2. Starting State Reconciliation

During Phase 0 workspace inspection, a prior Day 5 draft was already present in the repository (`src/nudisetu/audio/`, `frontend/`, `tests/unit/test_audio_frame.py`, `tests/integration/test_audio_gateway.py`). Auditing that code against Day 5 requirements uncovered and resolved the following gaps:

1. **Live ASGI WebSocket Driver Missing:** `pyproject.toml` listed `uvicorn>=0.34.0` without `uvicorn[standard]` / `websockets`, causing live Uvicorn on port `8000` to reject `/ws/audio` upgrades with `404 Not Found` while `TestClient` masked the gap in-process. Added `uvicorn[standard]>=0.34.0` and `websockets>=13.0`.
2. **Unfiltered Linear Resampling:** `frontend/src/audio/resampler.ts` previously performed linear interpolation without anti-aliasing filtering. Upgraded to a **Blackman-windowed Sinc low-pass band-limited resampler** (`resampleFloat32` + stateful `StreamingResampler`) and added multi-channel `mixToMono()`.
3. **Off-Main-Thread AudioWorklet Processing:** `frontend/public/audio-processor.js` previously forwarded raw 128-sample blocks to the main UI thread. Upgraded `AudioCaptureProcessor` to execute mono downmix, band-limited 16 kHz resampling, S16LE quantization, bounded 3200-sample queuing, fixed 320-sample frame emission via transferable `ArrayBuffer`s, and partial-frame zero-pad flushing on `stop`.
4. **Client Backpressure & Sequence Continuity:** Added `BackpressureFrameTransmitter` (`frontend/src/audio/framePacker.ts`) to bound `WebSocket.bufferedAmount` (`16,384` bytes) and pending frames (`25`), drop excess frames during congestion, expose `framesDropped` telemetry, and assign sequence numbers *only* to transmitted frames.
5. **Simulator UI Completeness & Cleanup:** Added explicit Connection Status, Microphone Permission Status, Audio Session Status, Frames Dropped (Backpressure), Audio Encoding, and full lifecycle cleanup across startup/error/unmount states in `frontend/src/audio/client.ts` and `frontend/src/App.tsx`.
6. **Backend Gateway Hardening:** Enforced `max_audio_session_duration_seconds` timeout, `max_audio_control_message_bytes` cap, rejection of empty/`"null"` `Origin` headers, strict initial sequence `0` validation, error responses on invalid mid-stream text control messages, and `frame_buffer.clear()` on session stop.

---

## 3. Backend Audio Subsystem (`src/nudisetu/audio/`)

- `constants.py`: Canonical format constants (`16000` Hz, `1` channel, `pcm_s16le`, `20` ms, `320` samples, `640` payload bytes, `8` header bytes, `648` total frame bytes), resource limits, close codes, and error codes.
- `schemas.py`: Pydantic v2 control schemas (`SessionStartMessage`, `SessionReadyMessage`, `SessionStopMessage`, `SessionStoppedMessage`, `AudioAckMessage`, `AudioErrorMessage`).
- `frame.py`: Strict `parse_audio_frame` and `pack_audio_frame` handling `!II` big-endian headers and exact 648-byte validation.
- `session.py`: `AudioSessionState` managing handshake initialization, contiguous sequence validation, bounded `deque` buffering, duration limit checking, periodic acknowledgements, and stop cleanup.
- `service.py`: Fault-tolerant PostgreSQL persistence reusing existing `voice_sessions` and `session_events` tables with zero raw audio storage.
- `router.py`: `WS /ws/audio` endpoint enforcing origin allowlisting, control message bounds, handshake validation, frame validation, session timeout, and disconnect cleanup.

---

## 4. Frontend Voice Simulator (`frontend/`)

- **Stack:** React 19, TypeScript 5.7, Vite 6, Vitest 2.1.
- **AudioWorklet (`public/audio-processor.js`):** Captures hardware microphone audio off the main UI thread, downmixes to mono, runs stateful Blackman-Sinc resampling to 16 kHz, quantizes to PCM S16LE, buffers up to 3,200 samples, and transfers 320-sample Int16 frames to the main thread.
- **Transport Client (`src/audio/client.ts`):** Requests `getUserMedia` strictly on user click, completes `session_start` / `session_ready` handshake prior to streaming, applies bounded backpressure via `BackpressureFrameTransmitter`, handles `ack` / `session_stopped` / `error` messages, and guarantees complete track + `AudioContext` + `WebSocket` teardown on stop or unmount.
- **UI (`src/App.tsx`):** Displays Connection Status, Microphone Permission, Audio Session Status, Start/Stop controls, RMS Input Volume Indicator, Canonical Format Specification, Live Telemetry (Frames Sent, Frames Acknowledged, Total Bytes Transmitted, Frames Dropped, Client/Server Duration), and Connection/Error event log.

---

## 5. Privacy, Security & Safety Carry-Forward

- **Localhost Binding:** `Settings.host` restricts server binding strictly to `127.0.0.1` or `localhost`; Vite binds to `127.0.0.1:5173`.
- **Origin Validation:** `/ws/audio` rejects unauthorized, empty, and `"null"` `Origin` headers with WebSocket close code `1008`.
- **No Raw Audio Persistence:** Verified via PostgreSQL inspection (`voice_sessions` and `session_events` store only session token, channel, duration, and protocol metadata) and repository file scan (zero `.wav`/`.pcm`/`.raw` files).
- **Carried-Forward Day 4 Safety Items (Unchanged):**
  1. `audit_events` lacks database-enforced immutability triggers (`0` triggers verified).
  2. Active PostgreSQL runtime role verified as `nudisetu_user` (with `UPDATE/DELETE/TRUNCATE` privileges on `audit_events`), whereas earlier remediation notes referenced `nudisetu_app`.
  3. Phone-number HMAC hashing and pepper management remain pending before real customer data.
  4. Lower-turnover business ADB threshold (`₹70,000`) remains provisional.
  5. Feb 29 registration anniversary convention (`March 1` in non-leap years) awaits business stakeholder sign-off.
