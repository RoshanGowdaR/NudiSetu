# Day 6 Local STT Feasibility Study & Benchmark Report

**Project:** NudiSetu  
**Date:** 2026-12-17  
**Host Hardware:** Windows 11 (AMD64), Python 3.14.0, 15.23 GB RAM (`1.23–1.84 GB` free during checks), NVIDIA RTX 3050 Laptop GPU (`6144 MiB` VRAM, `6001 MiB` free)  
**Policy Constraint:** 100% offline inference, zero cloud speech APIs, zero PII/loan data in test clips.

---

## 1. Candidate Comparison Matrix

All claims below distinguish **official author/model-card metrics** from **direct measurements on this NudiSetu workstation**.

| Criterion | Candidate A: **Shruti Kannada** (`udgamlabs/shruti-kannada`) | Candidate B: **Faster-Whisper** (`SYSTRAN/faster-whisper`) | Candidate C: **AI4Bharat IndicConformer** (`AI4Bharat/IndicConformerASR`) |
| :--- | :--- | :--- | :--- |
| **Kannada Support** | Yes (Kannada script; author-reported FLEURS `33.1%` WER, Kathbath `29.4%` WER) | Yes (Whisper multilingual; zero-shot base/small >100% WER per Udgam benchmark; fine-tuned `vasista22` ports ~`20.8%–29.7%` FLEURS WER) | Yes (high read/conversational Kannada accuracy; author-reported ~`11%–14%` WER across major Indic sets; `20.4%` FLEURS / `19.8%` Kathbath on ONNX int8 per Udgam table) |
| **English Support** | Yes (author-reported LibriSpeech test-clean `6.16%` WER; **measured locally** on offline SAPI English clip) | Yes (strong English across tiny..large-v3) | Primarily Indic + Indian English depending on checkpoint (`600M-multi` covers 22 scheduled Indian languages) |
| **Code-Switching (Kanglish)** | Native design goal (outputs Kannada in Kannada script + English in Latin script; `53.1%` English words preserved in Latin on DiarBench; `56.6%` conversational WER) | Weak out-of-the-box for Kannada-English script switching (often mis-scripts or hallucinates) | Native reference writes English words in Kannada script (`0%` Latin English in Udgam DiarBench comparison; `56.7%` native / `67.1%` mixed WER) |
| **Model Size** | `29.7 MB` (`shruti-kannada.cact`, 4-bit/8-bit, ~56M params; verified `29,742,447` bytes) | `~75 MB` (tiny) to `~1.6 GB` (large-v3-turbo) / `~3.1 GB` (large-v3) | `~600M` params (`indic-conformer-600m-multilingual`); `~120M` monolingual (`~137.7 MB` int8 ONNX port) |
| **Offline Inference** | Yes (**verified locally** in network-disabled sandbox after download) | Yes (local CTranslate2 after model download) | Yes (local PyTorch/NeMo or ONNX export after download) |
| **Windows Compatibility** | **Verified locally** (`win_amd64` `libcactus.dll` v4.2.2 loads via `cactus-compute` 4.3.1, though author model card marked Windows untested) | Yes (verified `pip --dry-run` resolves `ctranslate2-4.9.3-cp314-win_amd64.whl` and `onnxruntime-1.32.0-cp314-win_amd64.whl`) | Poor on native Windows (AI4Bharat requires custom `AI4Bharat/NeMo` `nemo-v2` fork with `reinstall.sh` Linux build scripts) |
| **Python 3.14 Compatibility** | **Verified locally** on Python `3.14.0` (pure-Python wheel `cactus_compute-4.3.1-py3-none-any.whl` + ctypes `libcactus.dll`) | **Dry-run verified** (`pip install --dry-run` resolves `cp314` wheels for `ctranslate2`, `onnxruntime`, `numpy`, `av`) | **Incompatible** with Python `3.14` (officially targets Python `3.10` + custom NeMo/PyTorch stack) |
| **RAM Estimate / Measured** | Author claim: `64 MB` mobile peak; **Measured locally:** `75.51 MB` RSS / `93.89 MB` peak RSS | Author/community estimate: `~1 GB` (tiny/base CPU INT8) to `~3–5 GB` (medium/large CPU INT8) | Heavy (PyTorch + NeMo stack + 600M weights: multiple GB RAM) |
| **VRAM Estimate** | `0 MB` (CPU-only `libcactus.dll`) | `~0.35 GB` (small INT8) to `~1.6 GB` (large-v3 INT8 CUDA) | Multi-GB CUDA recommended for 600M Conformer |
| **Installation Complexity** | Low (`cactus-compute` + HuggingFace model + `libcactus.dll`), requires `CACTUS_TELEMETRY=0` | Low-Moderate (`faster-whisper` + `ctranslate2` + `onnxruntime` CPU; CUDA optional) | High (custom `AI4Bharat/NeMo` fork, PyTorch/torchaudio, Python 3.10) |
| **Commercial Licence** | Apache-2.0 (`shruti-kannada`, `Cactus Whistle`, `cactus-compute`); dataset attributions (`CC-BY-4.0`) apply | MIT (`faster-whisper` and Whisper weights) | MIT (`IndicConformerASR` repo and weights) |
| **Known Limitations** | `56.6%` WER on mixed conversation (`69.5%` native); English words sometimes transliterated to Kannada; noise phrase repetition; numbers written as words | High baseline WER on Kannada without fine-tuning; weak code-switching | Python 3.10 / NeMo dependency mismatch with `.venv` (Python 3.14); outputs English words in Kannada script |

---

## 2. Isolated `cactus-compute` & Shruti Kannada Verification

To avoid altering `.venv` or loading experimental weights into the FastAPI server, verification ran in an isolated scratch virtual environment (`shruti_venv`, Python `3.14.0`, `cactus-compute==4.3.1`), with the model placed in git-ignored `models/asr/experimental/shruti-kannada/`:

1. **Checksum & File Integrity:**
   - `shruti-kannada.cact`: `29,742,447` bytes, SHA-256 `492cdfdea934061edfefd14f2bd1e0255468adc8d0f0e3e9c2847cee69d5d5d8` (**verified match**).
   - `libcactus.dll` (`4.2.2`, `win_amd64`): `2,068,480` bytes (manifest SHA-256 verified by `cactus.agent.fetch`).
2. **Telemetry Inspection & Disablement (`cactus/_telemetry.py`):**
   - Source inspection confirmed `cactus-compute` posts anonymous telemetry (`event`, `anon_id`, `version`, `engine`, `os`, `arch`, `python`) to a Supabase edge endpoint by default.
   - Setting `CACTUS_TELEMETRY=0` causes `_telemetry._enabled()` to return `False` (verified `telemetry_enabled: False` at runtime).
3. **Offline Execution Proof (Network-Disabled Sandbox, `HF_HUB_OFFLINE=1`):**
   - Executed inside the OS sandbox (zero outbound network access) against a non-sensitive `4.375 s` (`16 kHz` mono `16-bit`) English WAV generated offline via Windows SAPI (`Microsoft David`).
   - **Reference Text:** `"Hello good morning, please tell me how I can help you today"`
   - **Model Output:** `"hello good morning please tell me how i can help you today"` (`language: "en"`, `ttft_ms: 81.8`, `decode_tps: 78.9`)
   - **Latency:** Load `248.79 ms`, Transcription `278.32 ms` (`~15.7x` real-time on CPU).
   - **Process Memory:** `31.83 MB` baseline RSS → `65.52 MB` loaded → `75.51 MB` after transcription (`93.89 MB` peak working set).
4. **Kannada & Kanglish Clip Gap (Honest Disclosure):**
   - Local Windows SAPI has only English voices (`Microsoft David` / `Microsoft Zira`) and zero offline Kannada voices. Because cloud TTS APIs and customer audio are strictly prohibited, **Kannada and Kanglish clips were not transcribed locally** in Day 6 and remain pending consented/recorded local Kannada speech evaluation fixtures.

---

## 3. Technical Recommendation for Milestone 7 (Day 7 STT)

1. **Do NOT commit NudiSetu exclusively to Shruti Kannada for loan-entity extraction without a Kannada/Kanglish benchmark:** Its `56.6%` conversational WER and tendency to spell numbers as words / drop punctuation pose entity-extraction risks for loan qualification (`FOIR`, `salary`, `EMI`, `property value`), even though its `~94 MB` RAM footprint and Apache-2.0 licence make it an attractive edge fallback or second-pass experiment.
2. **Primary Day 7 Benchmark Plan:**
   - Record/curate a small, non-sensitive synthetic Kannada & Kanglish test set spoken locally via the Day 6 Voice Simulator (with explicit consent, zero real PII).
   - Benchmark **Shruti Kannada** (`cactus-compute` isolated or CLI with `CACTUS_TELEMETRY=0`) side-by-side against **Faster-Whisper** (`small` / `medium` INT8 on CPU or RTX 3050 CUDA, plus `vasista22` or `SraVaani`/`IndicConformer` ONNX ports via `onnxruntime-1.32.0` `cp314` wheel) on **latency, RSS/VRAM, and Kannada+English numeric/loan entity accuracy**.
   - Avoid pulling the custom `AI4Bharat/NeMo` Python 3.10 stack into `.venv`; if IndicConformer is benchmarked in Day 7, evaluate its **ONNX INT8 export** via `onnxruntime` (`cp314` wheel) rather than NeMo.
