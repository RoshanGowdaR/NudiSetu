# Project State: NudiSetu

**Current Date:** 2026-12-25  
**Active Milestone:** Milestone 7 — Multilingual Local STT Benchmarking & Experimental Architecture (Day 7)  
**Milestone Status:** **PARTIAL / 20 DISTINCT-RECORDING `kn` & `kn-en` CLIPS ACQUIRED (`129/129` Unit Tests Passing, `33/33` Frontend Vitest Passing, Vite Build Clean; Human Listening Review & `en-IN` Svarah Auth Pending; DB Tests Blocked With Docker Stopped — No Completion Tag Created)**

---

## 1. Day 6 Completed Work Summary

- [x] **VAD & Local STT Technology Research:**
  - Evaluated `webrtcvad-wheels` (`2.0.14.post1`, `cp314-win_amd64`, MIT, 0 extra deps) vs `silero-vad` (`onnxruntime` `1.32.0`) and selected `webrtcvad-wheels` for native `20 ms` (`640`-byte) frame alignment and `< 1 MB` overhead.
  - Benchmarked feasibility and dry-run compatibility across **Shruti Kannada** (`udgamlabs/shruti-kannada`, `cactus-compute==4.3.1`), **Faster-Whisper** (`1.2.1`, `ctranslate2==4.9.3` `cp314-win_amd64`), and **AI4Bharat IndicConformer** (NeMo Python 3.10 stack incompatible with `.venv` Python 3.14; ONNX port recommended for Day 7 benchmark).
- [x] **WebRTC VAD Implementation (`src/nudisetu/audio/vad.py`):**
  - Added `webrtcvad-wheels>=2.0.14` to `pyproject.toml` and `.venv`.
  - Implemented `VoiceActivityDetector` (`SILENCE -> SPEECH -> SILENCE` state machine) operating strictly on validated `640`-byte `AudioFrame.pcm_data` payloads (never the `8`-byte header).
  - Added validated VAD settings to `src/nudisetu/config.py`: `vad_enabled=True`, `vad_aggressiveness=1`, `vad_start_window_frames=5`, `vad_start_threshold=3`, `vad_end_silence_frames=15` (`300 ms`), `vad_pre_roll_frames=5` (`100 ms`), enforcing `vad_start_threshold <= vad_start_window_frames`.
  - Wired `VoiceActivityDetector` into `AudioSessionState`, `WS /ws/audio` (`router.py`), and `service.py` (emitting `speech_started` / `speech_ended` JSON events and flushing `finalize_vad()` on stop while logging only integer `speech_segments_count` and `total_speech_duration_ms`).
- [x] **Frontend Voice Simulator VAD Integration & Metrics Retention (`frontend/`):**
  - Added `src/audio/vadEvents.ts` (`parseVadServerEvent`, `VadTracker` with `markStopped()` retention vs `reset()` on new session) and updated `client.ts` & `App.tsx` to preserve final VAD and transport metrics (`speechSegmentsCount`, `totalSpeechDurationMs`, `serverFramesReceived`, `framesAcknowledged`, `framesDropped`) after Stop/disconnect while resetting cleanly when a new session starts, keeping full hardware/buffer teardown intact.
- [x] **Automated Testing & Build Verification:**
  - **Backend (`pytest -v`):** **140/140 passed, 0 failed, 0 skipped, 1 deprecation warning** in `6.52s` (`119` Day 1–5 regression + `17` VAD unit tests in `test_vad.py` + `4` VAD gateway integration tests in `test_vad_gateway.py`).
  - **Frontend (`npm test` & `npm run build`):** **26/26 Vitest tests passed** (`resampler`: 10, `framePacker`: 8, `vadEvents`: 4, `client`: 4) and `tsc -b && vite build` clean (`0` errors).
- [x] **Isolated Shruti Kannada STT Feasibility Experiment:**
  - Tested `cactus-compute==4.3.1` in an isolated scratch venv (`shruti_venv`) with `models/asr/experimental/shruti-kannada/shruti-kannada.cact` (`29,742,447` bytes, SHA-256 verified, git-ignored) and `libcactus.dll` (`4.2.2`, `2,068,480` bytes).
  - Confirmed `CACTUS_TELEMETRY=0` disables telemetry (`_telemetry._enabled() == False`) and ran transcription in the network-disabled sandbox (`HF_HUB_OFFLINE=1`) on a `4.375 s` offline Windows SAPI English WAV (`278.32 ms` latency, `75.51 MB` RSS / `93.89 MB` peak RSS). Kannada & Kanglish clips remain pending local consented speech fixtures.
- [x] **Live Browser & WebSocket VAD Verification:**
  - Replaced stale Day 5 Uvicorn `PID 23244` with Day 6 Uvicorn (`PID 28072` on `127.0.0.1:8000`) alongside Vite (`PID 28500` on `127.0.0.1:5173`).
  - Live browser session `0543f6ed-bd86-4fb2-9bab-b0a8123d12f5` streamed `3,528` frames (`70.56 s`, `2.18 MB`, `0` dropped, `0` errors) and emitted `37` `speech_started`/`speech_ended` pairs (`11,180 ms` total speech-active duration) on real microphone/ambient input, persisting only integer counters in PostgreSQL with zero audio files created. *(Observed short `60–100 ms` ambient triggers at `Mode 1`; deliberate two-sentence human English speech confirmation remains available interactively.)*
- [x] **Documentation Created:**
  - `docs/engineering/DAY_6_VAD_IMPLEMENTATION.md`
  - `docs/engineering/DAY_6_STT_FEASIBILITY.md`
  - `docs/engineering/DAY_6_TEST_REPORT.md`
  - `docs/architecture/VAD_AND_STT_ARCHITECTURE.md`

---

## 2. Carried-Forward Safety & Open Business Items

1. PostgreSQL `audit_events` does not yet have database-enforced immutability triggers (`0` triggers verified).
2. Runtime database role is `nudisetu_user` on `nudisetu_db` (with `UPDATE, DELETE, TRUNCATE` privileges on `audit_events`), whereas an earlier remediation note referenced `nudisetu_app`.
3. Phone-number HMAC hashing and cryptographic pepper/key management require implementation before handling real customer data.
4. Lower-turnover business ADB threshold (`₹70,000`) remains provisional pending lender confirmation.
5. Feb 29 registration anniversary convention (`March 1` in non-leap years) awaits business stakeholder confirmation.

---

## 3. Hardware Resource & Database Status

- **PostgreSQL Container:** `nudisetu_postgres` running (`Up (healthy)` on `127.0.0.1:5432->5432/tcp`, `37.03 MiB / 512 MiB`).
- **Alembic Version:** `d9635985dfe7` (head).
- **Existing Dev Processes:** Day 6 Uvicorn (`PID 28072` on `127.0.0.1:8000`) and Vite (`PID 28500` on `127.0.0.1:5173`) running healthy.
- **Host System Memory & Disk:** `15.23 GB` total RAM (`1.82 GB` free after live browser VAD verification); NVIDIA RTX 3050 Laptop GPU (`6144 MiB` total, `6001 MiB` free); `C:` drive `107.16 GB` free.

---

## 4. Day 7 Progress & Next Milestone Readiness

- **Active Branch:** `feature/day-07-multilingual-stt` (created from `origin/developer` merge commit `4131058`).
- **Day 7 Completed Deliverables:**
  - Implemented `src/nudisetu/stt/` (`normalization.py`, `metrics.py`, `manifest.py`, `provider.py`) and disabled-by-default `Settings` flags (`stt_enabled=False`, `stt_provider="disabled"`).
  - Created tracked manifest template `configs/stt_eval_manifest.template.json` and fetched 15 human-verified `CC-BY-4.0` `sarvamai/indic-diarbench` clips (`5 kn`, `10 kn-en`) into git-ignored `data/eval/`.
  - Benchmarked 3 isolated CPU-only local candidates offline:
    - **`Prahaladha/hima-asr-ONNX` (`q4`/`int8`):** `56.0%` WER (`kn`, `n=5`), `43.5%` mixed WER / `60.9%` Latin CS recall (`kn-en`, `n=10`), `0.136–0.191` RTF, `1,007.74 MB` peak RSS *(dual `apache-2.0-and-gemma` license — legal review required)*.
    - **`udgamlabs/shruti-kannada` (`Apache-2.0`):** `60.0%` WER (`kn`), `70.6%` mixed WER / `39.1%` Latin CS recall (`kn-en`), `0.076–0.086` RTF, `93.68 MB` peak RSS.
    - **`SYSTRAN/faster-whisper small` INT8 (`MIT`):** `100.0%` WER, `207%–293%` CER (hallucination loops), `1.693–2.491` RTF, `707.77 MB` peak RSS.
  - Added 24 unit tests (`164/164` pytest passing, `33/33` frontend Vitest passing, Vite build clean).
  - Created `DAY_7_STT_BENCHMARK.md`, `DAY_7_MODEL_LICENSING.md`, `DAY_7_TEST_REPORT.md`, and `STT_PROVIDER_ARCHITECTURE.md`.
- **Open Day 7 Blockers (Why No Completion Tag Was Created):**
  - Newly acquired `data/eval/day7_public/` (`kn=10`, `kn-en=10`, `17` unique recordings, `revision=92877bad8aab6e598167d91c6ee02aa8ca6ede09`) awaits user listening review via `listening_review_checklist.csv` (`0/20` human-verified) before re-benchmarking.
  - No local Hugging Face login/token found (`en-IN` `0/10` — gated `ai4bharat/Svarah` awaits user browser acceptance & local `hf auth login`).
  - Historical 15-clip benchmark (`kannada_nf_001`) remains preserved unchanged until the new 20 clips are reviewed and benchmarked.
  - Docker Desktop remains intentionally stopped (`nudisetu_postgres` unreachable on `127.0.0.1:5432`; DB integration tests blocked).
  - Legal review pending for Gemma Terms of Use (Section 3.2) on `Prahaladha/hima-asr-ONNX`.
  - Live WebSocket `transcription_result` UI integration remains deferred behind `stt_enabled=False`.

---

## 5. Git & GitHub Baseline Workflow

- **Remote (`origin`):** `https://github.com/RoshanGowdaR/NudiSetu.git` (private repository; authenticated via Git Credential Manager).
- **Initial Baseline Commit:** `fde371d361e562c7e7707378960c848be4a4c071` (`chore: establish NudiSetu baseline through Day 6`)
- **Annotated Baseline Tag:** `day-06-baseline` (pointing to `fde371d`)
- **Bootstrap Branches:** `main` (`origin` `HEAD` default), `developer`, and `feature/day-06-baseline` initialized at `fde371d`.
- **Day 7+ Rule:** All new commits must be pushed exclusively to `feature/<milestone-name>` branches created from `origin/developer`, followed by manual user PRs (`feature/*` -> `developer` -> `main`). See [GIT_BRANCHING_AND_RELEASE_WORKFLOW.md](../../docs/engineering/GIT_BRANCHING_AND_RELEASE_WORKFLOW.md).
