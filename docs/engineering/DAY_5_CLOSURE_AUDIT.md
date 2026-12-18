# NudiSetu Day 5 Closure Audit

**Audit Date:** 2026-12-17  
**Scope:** Independent code, test, database, Git, and runtime verification of Day 5 (Audio Pipeline & Browser Voice Simulator)  
**Constraint Compliance:** Zero implementation changes (`src/`, `frontend/` preserved untouched); no Day 6 components (STT, TTS, LLM, RAG) added; no commits or pushes performed.

---

## 1. Acknowledgement Semantics Verification

- **Server Behaviour (`src/nudisetu/audio/session.py:111-123`):**
  - The server sends `AudioAckMessage` **periodically**, NOT once per frame:
    ```python
    if self.frames_received == 1 or (self.frames_received % self.ack_interval == 0):
    ```
  - `settings.audio_ack_interval_frames` defaults to `25` (`DEFAULT_ACK_INTERVAL_FRAMES = 25`, i.e., `500 ms` at `20 ms`/frame).
- **Frontend Metric Calculation (`frontend/src/audio/client.ts:370-374`):**
  - On `MSG_ACK`, the client assigns `this.framesAcknowledged = data.frames_received`.
  - Thus `framesAcknowledged` represents the **cumulative count of audio frames confirmed received by the server** as of the latest periodic `ack` message — **not** the number of `ack` WebSocket messages received.
  - Note: On `MSG_SESSION_STOPPED` (`client.ts:375-380`), `client.ts` updates `serverDurationMs = data.total_duration_ms` (`25400 ms`) while leaving `framesAcknowledged` at the last periodic `ack` value (`1250`), leaving the final 20-frame tail (`1251..1270`) reflected in `Server Ack Duration` (`25.40 s`) and the `Server session_stopped: 1270 frames, 25400 ms` log line rather than incrementing `framesAcknowledged` to `1270`.
- **Reconciliation of the Reported `1,250` Value:**
  - During the live `25.4s` browser capture (`1,270` frames sent), the server emitted **`51` periodic `ack` messages**: frame `1` (seq `0`) plus every `25`th frame (`25, 50, ..., 1250`, ending at `Last Ack Seq #1249` with `frames_received = 1250`), followed by `1` `session_stopped` summary confirming `total_frames_received = 1270`.
- **Documentation Corrections Applied:**
  - Corrected `.planning/STATE.md` where `"1,250 acks"` inaccurately conflated cumulative acknowledged frames with `ack` message count.
  - Clarified periodic `ack` semantics (`51` periodic `ack` messages vs `1,250` cumulative acknowledged frames) in `docs/engineering/DAY_5_TEST_REPORT.md` and `.planning/ROADMAP.md`.

---

## 2. Frame Sequence Integrity Verification

- **Backpressure Drops Do Not Create Sequence Gaps (`frontend/src/audio/framePacker.ts:135-224`):**
  - `BackpressureFrameTransmitter` holds a bounded `queue` (`maxQueueFrames = 25`) of `Int16Array` payloads and checks `getBufferedAmount() > this.maxBufferedBytes` (`16,384` bytes) in `flush()`.
  - Congested or overflow frames are shifted out of `queue` and counted in `droppedFrames` **before** `packBinaryAudioFrame(this.nextSequence, samples)` is called.
  - `this.nextSequence++` executes **only** immediately after `sendBinary(packet)` (`framePacker.ts:216-217`), guaranteeing contiguous `0, 1, 2, ...` wire sequence numbers across any backpressure drops.
  - Directly verified by Vitest test `drops frames on backpressure while maintaining contiguous sequence numbers on transmitted frames` (`framePacker.test.ts`).
- **Server Rejection of Missing, Duplicate, and Out-of-Order Sequences (`src/nudisetu/audio/session.py:63, 95-102`):**
  - `initialize()` sets `self.expected_sequence = 0`.
  - `process_frame()` enforces strict equality: `if frame.sequence_number != self.expected_sequence: raise AudioFrameValidationError(ERR_UNEXPECTED_SEQUENCE, ...)`, then increments `self.expected_sequence += 1`.
  - Because only exact `expected_sequence` is accepted, missing sequences (e.g., `0 -> 2`, `0 -> 5`), non-zero initial sequences (`1`), duplicate sequences (`0 -> 0`), and backward out-of-order sequences (`0 -> 1 -> 0`) all fail closed with `ERR_UNEXPECTED_SEQUENCE` and WebSocket close code `1002`.
  - *Test observation:* Skipped sequences and non-zero initial sequence are explicitly exercised in `tests/unit/test_audio_frame.py` and `tests/integration/test_audio_gateway.py`; duplicate sequence rejection holds by the same `!=` invariant in `session.py:95` (not separately tested in an isolated test case).

---

## 3. Audio Processing Verification

- **Resampling & Anti-Aliasing (`frontend/src/audio/resampler.ts:37-199`, `frontend/public/audio-processor.js:11-145`):**
  - Uses a Blackman-windowed Sinc FIR low-pass resampler (`SINC_HALF_WIDTH = 12`, scaled to `halfWidth = max(12, ceil(12 * ratio))` = `36` source taps per side at `48 kHz -> 16 kHz`) with cutoff `cutoffRatio = 0.9 / ratio` (`7.2 kHz` for `16 kHz` target rate, below the `8 kHz` Nyquist limit).
  - Multi-channel input is downmixed to mono via equal-weight averaging (`mixInputToMono` / `mixToMono`).
  - Anti-aliasing verified in `resampler.test.ts`: an `18 kHz` out-of-band sine at `48 kHz` attenuates to `< 0.05` RMS while a `1 kHz` passband sine preserves `> 0.65` RMS.
- **Buffer Boundaries & Partial-Frame Flushing (`audio-processor.js:100-217`, `framePacker.ts:97-114`):**
  - `resampleBlock()` / `StreamingResampler` preserves `resampleHistory` overlap and fractional `nextSourcePos` across arbitrary block sizes (verified across `[128, 256, 97, 300, 128]` blocks in `resampler.test.ts`).
  - `pcmQueue` is bounded to `3,200` Int16 samples (`200 ms` at `16 kHz`). `emitReadyFrames()` extracts exact `320`-sample `Int16Array` frames (`640` bytes) and transfers `ArrayBuffer`s via `Transferable` list.
  - On `stop`, `flushPartialAndStop()` zero-pads any remaining `1..319` samples in `pcmQueue` to `320` samples (`isFinalFlushedFrame: true`). *(Note: up to `halfWidth` ≈ `36` unresampled lookahead samples in `resampleHistory`, i.e. `< 0.8 ms` at `48 kHz`, are cleared on stop.)*
  - Backend `parse_audio_frame()` (`src/nudisetu/audio/frame.py:43-101`) rejects any binary message not equal to `648` bytes or `sample_count != 320`.

---

## 4. Session Cleanup Verification

- **Microphone Tracks (`frontend/src/audio/client.ts:612-618`):** `cleanupAudio()` calls `track.stop()` on every `MediaStreamTrack` and sets `this.mediaStream = null`.
- **AudioContext (`client.ts:620-628`):** `cleanupAudio()` calls `await this.audioContext.close()` when `state !== 'closed'` and sets `this.audioContext = null`.
- **Pending Buffers:**
  - Worklet (`audio-processor.js:214-215`): clears `resampleHistory = new Float32Array(0)` and `pcmLength = 0` on `stop`.
  - Client (`client.ts:585`): resets `BackpressureFrameTransmitter` queue (`this.transmitter.reset(0)`).
  - Server (`session.py:129`): `AudioSessionState.stop()` calls `self.frame_buffer.clear()`.
- **Unexpected Disconnections:**
  - Client `ws.onclose` (`client.ts:393-410`) immediately sets `isStreamingAllowed = false`, stops the duration timer, invokes `cleanupAudio()`, and marks status `'error'` on non-`1000` close codes. Startup failures hit the `catch` block (`client.ts:459-478`) which also invokes `cleanupAudio()`.
  - Server `router.py` `finally` (`router.py:360-361`) calls `_finalize_session_stop()`, clearing `frame_buffer` and persisting `terminal_state = "aborted"` (on `WebSocketDisconnect`) or `"error"` / `"timeout"`. Verified in `test_unexpected_disconnect_cleanup`.

---

## 5. Privacy Verification

- **PostgreSQL Inspection (`nudisetu_postgres`):**
  - Queried `voice_sessions` (`33` rows) and `session_events` (`52` rows across `AUDIO_SESSION_STARTED`, `AUDIO_SESSION_STOPPED`, `CALL_STARTED`, `LANGUAGE_SELECTED`).
  - Live browser session `42f9d5a8-038d-4996-b323-814ebf094017` stored only:
    - `voice_sessions`: `channel = browser_simulator`, `terminal_state = completed`, `total_duration_seconds = 25`.
    - `session_events`: turn `0` (`{"channels": 1, "encoding": "pcm_s16le", "sample_rate": 16000, "protocol_version": "1.0.0", "frame_duration_ms": 20}`, `pii_redaction_verified = true`) and turn `1` (`{"terminal_state": "completed", "total_frames_received": 1270, "total_duration_seconds": 25}`, `pii_redaction_verified = true`).
  - Zero raw PCM bytes, audio blobs, or verbatim transcripts exist in database columns.
- **Filesystem & Logs:**
  - Recursive workspace scan for `*.wav, *.mp3, *.pcm, *.raw, *.ogg, *.m4a, *.flac, *.aac` (excluding `.venv`, `node_modules`, `.git`) returned **0 files**.
  - Inspection of `src/nudisetu/audio/{frame,session,service,router}.py` confirms zero logging of raw `pcm_data` or binary frame payloads.

---

## 6. Frontend Manual Testing Scope Distinction

- **What Was Verified:** Automated browser testing on `http://127.0.0.1:5173/` opened the real `Default - Microphone Array (AMD Audio Device)` hardware input, captured **ambient room audio** (`RMS: 0.3%–0.8%`), resampled `48 kHz -> 16 kHz`, streamed `1,270` frames (`803.7 KB`) to `ws://127.0.0.1:8000/ws/audio`, received `51` periodic acks + `session_stopped`, and released the microphone cleanly.
- **What Remains Pending:** Deliberate **interactive human speech testing** (a human user clicking **Start Session**, speaking into the microphone for several seconds, observing elevated RMS input volume meter activity, and clicking **Stop Session**) has **not** been performed and is explicitly marked as pending user verification.

---

## 7. Current Automated Test Results (Unmodified Code)

- **Backend (`.\.venv\Scripts\python.exe -m pytest -v`):**
  - **Collected:** `119` (`82` unit + `37` integration against live `nudisetu_postgres`)
  - **Result:** **`119 passed, 0 failed, 0 skipped, 1 warning`** in `6.19s`
  - **Warning:** `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` (`tests/integration/test_audio_gateway.py:8`)
- **Frontend (`npm test` & `npm run build` in `frontend/`):**
  - **Vitest:** `2` files passed, **`18 passed, 0 failed`** (`framePacker.test.ts`: `8`, `resampler.test.ts`: `10`) in `1.57s`
  - **TypeScript + Vite Build:** `0` errors (`33` modules built in `1.86s`)

---

## 8. Git Status Inspection

Output of `git status --short --branch`:

```text
## No commits yet on master
?? .editorconfig
?? .env.example
?? .gitignore
?? .planning/
?? README.md
?? alembic.ini
?? alembic/
?? artifacts/
?? configs/
?? data/
?? docker-compose.yml
?? docs/
?? frontend/
?? models/
?? pyproject.toml
?? scripts/
?? src/
?? tests/
```

No commits or pushes were executed.

---

## 9. System Memory & Runtime Resource Status

- **PostgreSQL Container:** `nudisetu_postgres` (`Up 32 minutes (healthy)` on `127.0.0.1:5432->5432/tcp`).
- **Uvicorn & Vite Daemons:** Stopped during audit (`task-228` cancelled; no background dev servers currently running).
- **Host System RAM:** `15.23 GB` total physical RAM; **`2.21 GB` free** at audit measurement (observed dropping to **`0.86 GB` free** earlier when Docker Desktop, Uvicorn, and Chromium browser were active concurrently).
- **Day 6 Advisory:** Before loading VAD/STT models in Day 6, close unnecessary host applications and confirm sufficient free RAM/VRAM headroom.

---

## 10. Closure Verdict

**Day 5 PASSES Closure Audit with Documentation Clarifications.**  
All core audio capture, resampling, binary framing, WebSocket validation, backpressure sequence preservation, cleanup, privacy, and automated test criteria are verified in code and live execution. Human-speech microphone confirmation remains optional/pending user interaction.
