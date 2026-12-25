# NudiSetu Day 7 Automated Test & Verification Report

**Date:** 2026-12-22  
**Branch:** `feature/day-07-multilingual-stt` (base: `4131058`)  
**Backend:** Pytest `9.2.0` (`pytest-asyncio 1.5.0`, `anyio 4.16.0`), Python `3.14.0` (Windows 11 AMD64)  
**Frontend:** Vitest `2.1.9`, TypeScript `tsc -b`, Vite `6.4.6`  
**Database:** PostgreSQL 16 (`nudisetu_postgres` on `127.0.0.1:5432`, `Up (healthy)`, `32.64 MiB / 512 MiB`)

---

## 1. Automated Test Results

### 1.1 Backend Python Suite (`.\.venv\Scripts\python.exe -m pytest -v`)
- **Total Collected:** `164` (`140` Day 1–6 regression + `24` new Day 7 STT unit tests)
- **Passed:** **`164`**
- **Failed:** **`0`**
- **Skipped:** **`0`**
- **Warnings:** **`1`** (pre-existing `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` from `tests/integration/test_audio_gateway.py:8`)
- **Duration:** `5.34s`

| New Day 7 Test File | Tests | Coverage |
| :--- | :---: | :--- |
| `tests/unit/test_stt_normalization_metrics.py` | 15 | Unicode NFC, Kannada preservation, English lowercasing, tag stripping, Kanglish dual-script preservation, Indic DiarBench `mixed`/`native` parsing, script mismatch flagging, WER/CER Levenshtein exactness, empty ref/hyp safety, RTF validation, code-switch Latin recall, incomplete-category aggregation, manifest template loading & duplicate/missing-field rejection |
| `tests/unit/test_stt_provider.py` | 9 | `Settings.stt_enabled=False` & `stt_provider="disabled"` defaults, `DisabledSTTProvider`, PCM input validation (empty, sample rate, odd bytes, max duration), `AsyncSTTRunner` feature-flag gate, unavailable provider, non-blocking `asyncio.to_thread` execution, timeout enforcement (`STTTimeoutError`), safe failure wrapping, zero transcript text in application logs |

All Day 1–6 regression tests (audio frame, WebSocket gateway, WebRTC VAD, PostgreSQL business schema, deterministic loan policy engine) passed without changes.

### 1.2 Frontend Test & Production Build (`frontend/`)
- **Vitest (`npm test`):** **`5` files passed, `33 passed, 0 failed`** (`2.93s`)
  - `src/audio/__tests__/resampler.test.ts`: `10 passed`
  - `src/audio/__tests__/framePacker.test.ts`: `8 passed`
  - `src/audio/__tests__/vadEvents.test.ts`: `4 passed`
  - `src/audio/__tests__/client.test.ts`: `4 passed`
  - `src/audio/__tests__/logScroll.test.ts`: `7 passed`
- **Production Build (`npm run build` / `tsc -b && vite build`):** Succeeded cleanly in `3.17s` (`35` modules transformed).

*No live frontend transcription UI was added in Day 7 (`stt_enabled=False` by default, `en-IN` benchmark incomplete), so VAD metrics retention and internal log scroll behavior remain unmodified.*

---

## 2. Offline STT Benchmark Execution Summary

- **`udgamlabs/shruti-kannada`** (`shruti_venv`, `CACTUS_TELEMETRY=0`, `HF_HUB_OFFLINE=1`, network-disabled sandbox): **15/15 clips executed cleanly** (`169.87 ms` load, `93.68 MB` peak RSS).
- **`Prahaladha/hima-asr-ONNX` (`q4` encoder / `int8` decoder)** (`hima_venv`, `tokenizers<1`, `HF_HUB_OFFLINE=1`, network-disabled sandbox): **15/15 clips executed cleanly** (`3,267.53 ms` load, `1,007.74 MB` peak RSS).
- **`SYSTRAN/faster-whisper small` INT8** (`fw_venv`, `beam_size=1, temperature=0.0`, numpy WAV bypass for `PyAV 19.1.0`, `HF_HUB_OFFLINE=1`, network-disabled sandbox): **15/15 clips executed cleanly** (`3,143.74 ms` load, `707.77 MB` peak RSS).
- **Incomplete Category:** `en-IN` (`0/10` clips) — no authorized ungated human Indian English dataset available without bypassing `ai4bharat/Svarah` gating.

---

## 3. Privacy, Security & Git Hygiene Verification

- Zero raw PCM audio written to disk or PostgreSQL by `nudisetu.stt`.
- Zero transcript text written to PostgreSQL, `voice_sessions`, `session_events`, `audit_events`, or application logs (verified by `test_runner_never_logs_transcript_text`).
- Model weights (`models/asr/experimental/*`) and evaluation audio/results (`data/eval/*`) are excluded via `.gitignore`.
- Main `.venv` remains free of PyTorch, CUDA, `faster-whisper`, and `cactus-compute`.
- Because `en-IN` has `0/10` clips and `kn` has `5/10` clips, **no completion tag (`day-07-stt-benchmark`) is created** for this partial benchmark milestone.

---

## 4. Acquisition Pack Verification Run (`2026-12-25`)

- **New Unit Tests (`tests/unit/test_fetch_indic_diarbench.py` — 4 tests):** Verified `get_audio_url()` (`list`/`dict`/`str`/empty), `classify()` (`kn`/`kn-en`/tags), distinct `recording_id` selection, and `nudisetu.stt.manifest.load_eval_manifest()` compatibility.
- **Unit Suite (`pytest tests/unit -v`):** **`127 passed in 3.54s`** (`123` prior + `4` new acquisition helper tests).
- **Full Backend Baseline (`pytest -q`, Docker Desktop stopped):** `146 passed, 17 skipped, 1 failed, 1 warning in 73.11s` — `nudisetu_postgres` was unreachable (`ConnectionRefusedError: [WinError 1225]`), causing `test_no_raw_audio_persistence_in_database` to fail and `17` live DB integration tests to skip. *(Docker Desktop was left stopped.)*
- **Frontend Suite (`npm test` & `npm run build`):** **`5` files, `33 passed, 0 failed`** (`2.23s`); Vite production build clean (`1.38s`, `35` modules).
- **Existing Local WAV Integrity (`data/eval/manifest.json`):** `kn`: `5` clips (`13.07s`, `1` recording `kannada_nf_001`, `3` speakers); `kn-en`: `10` clips (`36.89s`, `1` recording `kannada_nf_001`, `4` speakers); `0` format errors (`16 kHz`, mono, PCM16).
- **Live Acquisition Fetch:** Blocked by offline host (`datasets-server.huggingface.co`, `huggingface.co`, `github.com` timed out; `1.1.1.1` unreachable). No completion tag created.
