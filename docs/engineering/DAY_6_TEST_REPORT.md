# NudiSetu Day 6 Automated Test & Verification Report

**Date:** 2026-12-17  
**Backend Test Framework:** Pytest 9.2.0 (`pytest-asyncio` 1.5.0, `anyio` 4.16.0) — Python 3.14.0 (Windows 11 AMD64)  
**Frontend Test Framework:** Vitest 2.1.9 & TypeScript `tsc -b` + Vite 6.4.6 — Node.js v24.11.1  
**Database:** PostgreSQL 16 (`nudisetu_postgres` on `127.0.0.1:5432`, `Up (healthy)`, Alembic head `d9635985dfe7`)

---

## 1. Test Inventory & Results Summary

### 1.1 Backend Python Suite (`.\.venv\Scripts\python.exe -m pytest -v`)

- **Total Collected:** `140` (`119` Day 1–5 regression + `21` new Day 6 VAD tests)
- **Passed:** `140` (`100%`)
- **Failed:** `0`
- **Skipped:** `0`
- **Warnings:** `1` (`StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` from `tests/integration/test_audio_gateway.py:8`)
- **Execution Duration:** `6.52s`

| Suite Layer | File | Test Count | Status |
| :--- | :--- | :---: | :---: |
| **Unit** | `tests/unit/test_app_import.py` | 3 | Passed |
| **Unit** | `tests/unit/test_audio_frame.py` | 12 | Passed |
| **Unit** | `tests/unit/test_business_models.py` | 5 | Passed |
| **Unit** | `tests/unit/test_config.py` | 6 | Passed |
| **Unit** | `tests/unit/test_health_endpoints.py` | 4 | Passed |
| **Unit** | `tests/unit/test_policy_engine.py` | 31 | Passed |
| **Unit** | `tests/unit/test_pydantic_schemas.py` | 18 | Passed |
| **Unit** | `tests/unit/test_session_lifecycle.py` | 3 | Passed |
| **Unit (Day 6)** | `tests/unit/test_vad.py` | 17 | Passed |
| **Integration** | `tests/integration/test_audio_gateway.py` | 20 | Passed |
| **Integration** | `tests/integration/test_business_data_integration.py` | 11 | Passed |
| **Integration** | `tests/integration/test_policy_persistence_integration.py` | 4 | Passed |
| **Integration** | `tests/integration/test_postgres_integration.py` | 2 | Passed |
| **Integration (Day 6)** | `tests/integration/test_vad_gateway.py` | 4 | Passed |
| **Total** | **All `tests/`** | **140** | **140 Passed** |

### 1.2 Frontend Vitest & Build Suite (`frontend/`)

- **Vitest (`npm test`):** `4` test files passed, **`26 passed, 0 failed`** (`1.42s`)
  - `src/audio/__tests__/resampler.test.ts`: `10` tests passed
  - `src/audio/__tests__/framePacker.test.ts`: `8` tests passed
  - `src/audio/__tests__/vadEvents.test.ts` (Day 6): `4` tests passed (valid `speech_started`/`speech_ended` parsing, non-VAD passthrough, malformed payload rejection, multi-segment state transitions, `markStopped()` retention, and `reset()` cleanup)
  - `src/audio/__tests__/client.test.ts` (Day 6): `4` tests passed (final VAD & transport metrics preserved after `stopSession` + hardware teardown verified, full reset on next session start with zero stale carry-over, cleanup & retention on unexpected WebSocket disconnect, clean handling of microphone permission denial)
- **Production Build (`npm run build`):** `tsc -b && vite build` passed with `0` errors (`34` modules transformed in `2.02s`).

---

## 2. Day 6 VAD Coverage Breakdown

- **Unit (`tests/unit/test_vad.py` — 17 tests):**
  - Default initialization and `Settings` validator (`vad_start_threshold <= vad_start_window_frames`, `vad_aggressiveness` bounds).
  - Rejection of unsupported aggressiveness (`-1`, `4`, `99`, `True`, `"1"`, `1.5`).
  - Real `webrtcvad.Vad` execution on silence (`30` frames -> zero speech events) and valid `20 ms` `640`-byte PCM input.
  - Rejection of empty, short, non-bytes, and `648`-byte header-prefixed frames (`ERR_INCORRECT_PAYLOAD_LENGTH`).
  - Deterministic state machine tests: rolling `3/5` start threshold vs `2/5` non-trigger, `14`-frame hangover pause preservation, `15`-frame end-of-speech transition without duplicate events, active-speech `finalize()` on stop, and bounded pre-roll buffer reset.
- **Integration (`tests/integration/test_vad_gateway.py` — 4 tests):**
  - Real `webrtcvad` silence session over `WS /ws/audio` (`session_ready` exposes `vad_enabled=True`, `vad_aggressiveness=1`, zero speech events emitted).
  - Deterministic multi-utterance WebSocket session verifying `speech_started -> speech_ended -> speech_started -> speech_ended` sequence, segment counts, and zero audio payloads in JSON messages.
  - Unexpected disconnect during active speech verifying graceful cleanup and subsequent session health.
  - Real PostgreSQL `voice_sessions` / `session_events` check confirming integer `speech_segments_count` and `total_speech_duration_ms` persistence with zero raw audio or transcript storage.

---

## 3. Isolated Shruti Kannada STT Feasibility Verification

- Executed in isolated scratch venv (`cactus-compute==4.3.1`, Python `3.14.0`, `CACTUS_TELEMETRY=0`, `HF_HUB_OFFLINE=1`) inside the network-disabled sandbox:
  - Verified SHA-256 of `shruti-kannada.cact` (`29,742,447` bytes) and `libcactus.dll` (`2,068,480` bytes).
  - Verified `_telemetry._enabled() == False`.
  - Transcribed `4.375 s` offline SAPI English clip (`"Hello good morning, please tell me how I can help you today"`) in `278.32 ms` (`ttft_ms: 81.8`, `75.51 MB` RSS / `93.89 MB` peak RSS).
  - Kannada and Kanglish live evaluation clips were not available offline on the host (no local Kannada SAPI voice) and remain pending Day 7 local speech fixtures.

---

## 4. Live Browser & WebSocket VAD Verification

1. **Service Restart & Endpoint Checks:**
   - Verified stale Day 5 Uvicorn `PID 23244` on `127.0.0.1:8000`, stopped it cleanly, and started Day 6 Uvicorn (`PID 28072`) on `127.0.0.1:8000`.
   - Verified Vite (`PID 28500` on `127.0.0.1:5173`) serving Day 6 `App.tsx` (`Voice Activity Detection`).
   - Verified `GET /health/live` (`{"status":"alive"}`), `GET /health/ready` (`{"status":"ready","database":"connected"}`), and live `WS /ws/audio` handshake returning `vad_enabled: true`, `vad_aggressiveness: 1` (`188c7087-f6be-4266-9a66-08ea283ae5c1`).
2. **Live Browser Microphone Session (`0543f6ed-bd86-4fb2-9bab-b0a8123d12f5`):**
   - Opened `http://127.0.0.1:5173/` and started capture on `Default - Microphone Array (AMD Audio Device)` (`48,000 Hz` resampled to `16,000 Hz`, `VAD=mode 1`).
   - Streamed `3,528` frames (`2.18 MB`, `70.56 s`, `0` frames dropped, `3,525` cumulative frames acknowledged via periodic acks, `Last Ack Seq #3524`, `0` browser console or WebSocket errors).
   - Real-time microphone/room input triggered **`37` `speech_started` / `speech_ended` event pairs** (`event #1`..`#74`) totaling **`11,180 ms` (`11.18 s`)** of speech-active duration (including segments of `2,140 ms` and `2,300 ms`, alongside short `60–100 ms` ambient noise triggers under `vad_aggressiveness=1`).
   - Clicking **Stop Session** stopped the microphone track, closed `AudioContext`, received `session_stopped` (`3528` frames, `70560 ms`), and closed WebSocket cleanly (`1000`). *(Post-run correction applied & verified via `client.test.ts` + `vadEvents.test.ts`: `stopSession()` now calls `vadTracker.markStopped()` and records `serverFramesReceived` from `session_stopped`, keeping final Speech Segments Detected, Speech-Active Duration, Total Received Frames, Frames Acknowledged, and Frames Dropped visible until a new session starts.)*
3. **PostgreSQL & Privacy Verification:**
   - `voice_sessions` recorded `id = 0543f6ed-bd86-4fb2-9bab-b0a8123d12f5`, `channel = browser_simulator`, `terminal_state = completed`, `total_duration_seconds = 70`.
   - `session_events` recorded `AUDIO_SESSION_STARTED` and `AUDIO_SESSION_STOPPED` (`{"terminal_state": "completed", "speech_segments_count": 37, "total_frames_received": 3528, "total_duration_seconds": 70, "total_speech_duration_ms": 11180}`, `pii_redaction_verified = t`).
   - Recursive workspace scan confirmed `0` raw audio files created.
4. **Limitation / User Confirmation:**
   - Automated browser testing used live ambient/microphone input without a human deliberately reading the two structured English sentences + `500 ms` pause; deliberate human two-utterance verification remains available interactively at `http://127.0.0.1:5173/`.
   - Observed `60–100 ms` false/ambient triggers at `vad_aggressiveness=1` + `vad_start_threshold=3/5`; tuning to `vad_aggressiveness=2` or `3` is recommended when evaluating Day 7 STT segmentation.
