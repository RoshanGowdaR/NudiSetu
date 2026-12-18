# NudiSetu Day 5: Audio Pipeline Automated & Live Verification Report

**Date:** 2026-12-17  
**Backend Test Runner:** Pytest 9.2.0 (`pytest-asyncio` 1.5.0, `anyio` 4.16.0) — Python 3.14.0 (Windows 11 AMD64)  
**Frontend Test Runner:** Vitest 2.1.9 & TypeScript `tsc -b` + Vite 6.4.6 — Node.js v24.11.1  
**Database:** PostgreSQL 16 (`nudisetu_postgres` on `127.0.0.1:5432`, `Up (healthy)`, Alembic head `d9635985dfe7`)  

---

## 1. Test Baseline Reconciliation (87 vs 90 Discrepancy)

Previous Day 4 documentation referenced 87 passing tests while an earlier summary's category breakdown summed to 90. Reconciling directly against `pytest` collection confirms the exact pre-Day-5 baseline was **87 tests** (`70` unit + `17` integration):

| Suite Layer | File | Pre-Day-5 Baseline | Day 5 Additions | Current Total |
| :--- | :--- | :---: | :---: | :---: |
| **Unit** | `tests/unit/test_app_import.py` | 3 | — | 3 |
| **Unit** | `tests/unit/test_business_models.py` | 5 | — | 5 |
| **Unit** | `tests/unit/test_config.py` | 6 | — | 6 |
| **Unit** | `tests/unit/test_health_endpoints.py` | 4 | — | 4 |
| **Unit** | `tests/unit/test_policy_engine.py` | 31 | — | 31 |
| **Unit** | `tests/unit/test_pydantic_schemas.py` | 18 | — | 18 |
| **Unit** | `tests/unit/test_session_lifecycle.py` | 3 | — | 3 |
| **Unit** | `tests/unit/test_audio_frame.py` | 0 | 12 | 12 |
| **Integration** | `tests/integration/test_postgres_integration.py` | 2 | — | 2 |
| **Integration** | `tests/integration/test_business_data_integration.py` | 11 | — | 11 |
| **Integration** | `tests/integration/test_policy_persistence_integration.py` | 4 | — | 4 |
| **Integration** | `tests/integration/test_audio_gateway.py` | 0 | 20 | 20 |
| **Total Python** | **All `tests/`** | **87** | **32** | **119** |

---

## 2. Backend Automated Test Results

Command executed against live `nudisetu_postgres`:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

- **Total Collected:** `119`
- **Passed:** `119` (`100%`)
- **Failed:** `0`
- **Skipped:** `0`
- **Warnings:** `1` (`StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` from `tests/integration/test_audio_gateway.py`)
- **Duration:** `6.19s` (re-verified during Day 5 Closure Audit)

### Day 5 Backend Coverage Highlights
- Handshake validation: valid handshake, server UUIDv4 generation when `session_id` omitted, invalid protocol version (`UNSUPPORTED_VERSION`), invalid sample rate (`UNSUPPORTED_SAMPLE_RATE`), invalid channels (`UNSUPPORTED_CHANNELS`), unsupported encoding (`UNSUPPORTED_ENCODING`), audio before handshake (`AUDIO_BEFORE_HANDSHAKE`).
- Frame & control validation: valid 648-byte frame & `ack`, empty/`<8`-byte header (`INVALID_FRAME_HEADER`), invalid payload length (`INCORRECT_PAYLOAD_LENGTH`), invalid sample count (`INCORRECT_SAMPLE_COUNT`), non-zero initial & out-of-order sequence (`UNEXPECTED_SEQUENCE`), oversized frame (`OVERSIZED_FRAME`), invalid mid-stream text control (`INVALID_CONTROL_MESSAGE`).
- Lifecycle, security & cleanup: graceful `session_stop`, unexpected disconnect cleanup, `max_audio_session_duration_seconds` timeout (`SESSION_TIMEOUT`), bounded buffer cleanup on stop, origin allowlist acceptance and rejection (`evil`, empty `""`, `"null"`), zero raw audio persistence in PostgreSQL.

---

## 3. Frontend Automated Test & Build Results

Commands executed in `frontend/`:

```powershell
npm test
npm run build
```

- **Vitest Result:** `2` test files passed, **`18 passed, 0 failed`** (`1.57s`)
  - `src/audio/__tests__/resampler.test.ts` (`10` tests): stereo-to-mono downmix, 48 kHz -> 16 kHz and 44.1 kHz -> 16 kHz resampling, anti-aliasing attenuation (>18 kHz attenuated while 1 kHz passband preserved), 16 kHz passthrough, `StreamingResampler` across variable block sizes, invalid sample-rate rejection, Float32 -> S16LE conversion & clamping, RMS calculation.
  - `src/audio/__tests__/framePacker.test.ts` (`8` tests): 648-byte frame packing, header validation, monotonic sequence numbering, partial chunk buffering, zero-padded incomplete frame flush at stop, bounded buffer cap, reset, and `BackpressureFrameTransmitter` drop behavior preserving contiguous sequence numbers (`0, 1` after dropping 2 congested frames).
- **Production Build (`tsc -b && vite build`):** Passed with `0` TypeScript errors (`33` modules transformed in `1.86s`).

---

## 4. Live Browser & End-to-End Streaming Verification

Verified live in browser against Uvicorn (`127.0.0.1:8000`), Vite (`127.0.0.1:5173`), and PostgreSQL (`127.0.0.1:5432`):

1. **Simulator UI & Asset Check:** All UI controls, status badges, telemetry cards, canonical format fields, and `/audio-processor.js` loaded with HTTP `200 OK` and `0` browser console errors.
2. **Live Ambient Microphone & WebSocket Streaming Session (`42f9d5a8-038d-4996-b323-814ebf094017`):**
   - Microphone device `Default - Microphone Array (AMD Audio Device)` granted at `48,000 Hz` and resampled via `AudioWorklet` to `16,000 Hz` (capturing ambient room audio at `RMS: 0.3%–0.8%`).
   - Status transitioned cleanly to `Connected`, `Granted`, `Streaming`.
   - After ~3s: `139` frames sent (`88.0 KB`), `125` frames cumulatively acknowledged across periodic server acks (`Last Ack Seq #124`, `2.50 s`), `0` dropped frames.
   - At graceful Stop (~25s): `1,270` frames sent (`803.7 KB`), `1,250` frames cumulatively acknowledged via `51` periodic server `ack` messages (`ack_interval = 25`: frame `1` + multiples of `25` up to `1250`, `Last Ack Seq #1249`), `0` dropped frames; `session_stopped` confirmed all `1,270` frames (`25400 ms`); WebSocket closed (`1000`); microphone track and `AudioContext` closed cleanly.
3. **PostgreSQL Verification:** `voice_sessions` recorded `channel = browser_simulator`, `terminal_state = completed`, `total_duration_seconds = 25`; `session_events` recorded `AUDIO_SESSION_STARTED` and `AUDIO_SESSION_STOPPED` (`pii_redaction_verified = true`, zero raw audio).
4. **Pending Interactive Human Speech Step:** Automated browser testing captured ambient room audio only; deliberate human speech verification (speaking aloud for several seconds to observe elevated RMS VU meter response) remains pending user confirmation. See [DAY_5_CLOSURE_AUDIT.md](DAY_5_CLOSURE_AUDIT.md).
