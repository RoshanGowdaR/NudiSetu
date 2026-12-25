# Day 7 Multilingual Local STT Benchmark Report

**Date:** 2026-12-22  
**Branch:** `feature/day-07-multilingual-stt` (base: `4131058` on `origin/developer`)  
**Benchmark Status:** **PARTIAL / INCOMPLETE (`kn`: 5/10 partial, `kn-en`: 10/10 evaluated, `en-IN`: 0/10 incomplete)** — *"Benchmark incomplete — additional human-verified samples required."*

---

## 1. Environment & Host Hardware Measurements

| Property | Measured Value |
| :--- | :--- |
| **OS / Python (Main `.venv`)** | Windows 11 AMD64 / Python `3.14.0` (isolated benchmark venvs: `shruti_venv`, `hima_venv`, `fw_venv`) |
| **System RAM** | `15.23 GB` total (`4.51 GB` free at pre-benchmark audit; `1.7 GB` free at post-run check) |
| **GPU / VRAM** | NVIDIA GeForce RTX 3050 6GB Laptop GPU (`6144 MiB` total, `0 MiB` used, `6001 MiB` free; driver `610.91`) — **all Day 7 benchmarks ran CPU-only** |
| **Disk (`C:`)** | `100.87 GiB` (`108,303,355,904` bytes) free |
| **Docker PostgreSQL** | `nudisetu_postgres` `Up (healthy)` on `127.0.0.1:5432`, `32.64 MiB / 512 MiB` (`0.01%` CPU) |
| **Model Weights Disk Usage** | `shruti-kannada`: `28.36 MB` (`29,742,806` B); `hima-asr-onnx`: `453.45 MB` (`475,479,385` B); `faster-whisper`: `463.69 MB` (`486,213,474` B) |

---

## 2. Evaluation Dataset & Sources (Part 6)

- **Source Used:** **`sarvamai/indic-diarbench`** (`Kannada`, `test` split, ungated, **`CC-BY-4.0`**, 16 kHz mono WAV, human-corrected & time-aligned).
  - Sliced strictly non-overlapping single-speaker near-field utterances (`1.5 s`–`12.0 s`), zero PII, zero customer/loan data, saved in git-ignored `data/eval/`.
  - **Dataset Limitation Disclosed:** The HuggingFace `datasets-server` `rows` endpoint exposes the first `13` of `89` Kannada test rows without downloading the `955.96 MB` Parquet archive; all 15 sliced utterances originated from **`recording_id = kannada_nf_001`** (`Near field`). Multi-recording diversity requires downloading the full Parquet or collecting consented local recordings.
- **Per-Category Counts:**
  - **`kn` (Pure Kannada):** **`5 / 10` (partial)** — Kannada-only transcripts, no parenthetical English.
  - **`kn-en` (Kanglish code-switched):** **`10 / 10` (evaluated)** — dual ground truth maintained (`mixed`: English words in Latin script; `native`: all words in Kannada script).
  - **`en-IN` (Indian English):** **`0 / 10` (incomplete)** — Official `ai4bharat/Svarah` (`CC-BY-4.0`) is gated (`gated=auto`). Untagged third-party mirrors (`Bhargav0044/svarah1`, `skbose/indian-english-nptel-test`), US English (`google/fleurs` `en_us`), and synthetic TTS demos were **explicitly excluded**.
- **Template:** Empty non-PII manifest template tracked at [stt_eval_manifest.template.json](../../configs/stt_eval_manifest.template.json).

---

## 3. Reproducible Benchmark Results (Same 15 Clips, CPU-Only, Offline)

All predictions were scored identically with `nudisetu.stt.metrics.score_sample()` and `aggregate_by_language()` (Unicode NFC, punctuation stripped, English lowercased, Kannada preserved, zero transliteration).

### 3.1 Per-Model Accuracy & Latency

| Model | License | Runtime / Precision | Load (ms) | Peak RSS (MB) | `kn` (`n=5`)<br/>WER / CER / RTF / Mismatch | `kn-en` (`n=10`)<br/>WER(mixed) / WER(native) / CER / RTF / CS Latin Recall | `en-IN` (`n=0`) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **`Prahaladha/hima-asr-ONNX`** (`q4` enc / `int8` dec) | `apache-2.0-and-gemma` *(Gemma Sec 3.2 review req.)* | `onnxruntime 1.32.0` CPU (no PyTorch; `tokenizers<1`) | `3,267.53` | `1,007.74` | **`56.0%` / `21.0%` / `0.191` / `0`** | **`43.5%` / `55.8%` / `21.6%` / `0.136` / `60.9%`** | Incomplete (`0/10`) |
| **`udgamlabs/shruti-kannada`** (`29.7 MB` `.cact`) | `Apache-2.0` | `cactus-compute 4.3.1` Whistle CPU (`CACTUS_TELEMETRY=0`) | **`169.87`** | **`93.68`** | `60.0%` / `27.6%` / **`0.086`** / `0` | `70.6%` / `77.9%` / `37.4%` / **`0.076`** / `39.1%` | Incomplete (`0/10`) |
| **`SYSTRAN/faster-whisper small`** | `MIT` | `faster-whisper 1.2.1` / `ctranslate2 4.9.4` CPU INT8 (`beam_size=1, temp=0.0`) | `3,143.74` | `707.77` | `100.0%` / `293.4%` / `2.491` / `0` | `100.0%` / `100.0%` / `207.1%` / `1.693` / `0.0%` | Incomplete (`0/10`) |

### 3.2 Memory Breakdown (MB)

| Model | Baseline RSS | Loaded RSS | End RSS | Peak RSS |
| :--- | :---: | :---: | :---: | :---: |
| **Shruti Kannada** | `31.67` | `65.32` | `83.88` | **`93.68`** |
| **Faster-Whisper `small` INT8** | `50.81` | `329.82` | `352.20` | `707.77` |
| **Hima-ASR ONNX `q4`** | `50.34` | `736.85` | `1,004.14` | `1,007.74` |

### 3.3 Candidate Rejected / Deferred
- **`AI4Bharat IndicConformer 120M ONNX` (`trysem/indicconformer-120m-onnx`, `493 MB`):** Not benchmarked in Day 7. Upstream NeMo requires Python `3.10` (incompatible with `.venv` Python `3.14`), and the community CTC-only export emits Kannada script only (no Latin code-switching). Recommended for future Kannada-only comparison if needed.
- **`SYSTRAN/faster-whisper small` INT8 (vanilla):** Rejected as primary Kannada/Kanglish candidate — **`100.0%` WER** with severe Kannada character repetition loops (`293.4%` CER on `kn`, `207.1%` CER on `kn-en`), `0.0%` Latin code-switch recall, and `1.69–2.49x` **slower** than real-time on CPU. (`beam_size=5` consumed ~`1,419` CPU-seconds and `903.7 MB` RSS before cancellation.)

---

## 4. Documented Claims vs Independently Reproduced Results

| Model | Author / Official Claims | Independently Reproduced (Day 7) | Unverified / Pending |
| :--- | :--- | :--- | :--- |
| **Shruti Kannada** | `33.1%` FLEURS, `29.4%` Kathbath, `56.6%` mixed / `69.5%` native DiarBench, `53.1%` Latin retention, `64 MB` mobile peak | `60.0%` WER (`kn`, `n=5`), `70.6%` mixed / `77.9%` native (`kn-en`, `n=10`), `39.1%` Latin recall, `93.68 MB` peak RSS, `0.076–0.086` RTF | `en-IN` human speech WER; multi-recording / noisy far-field / loan-entity WER |
| **Hima-ASR ONNX `q4`** | `11.1%` Kannada overall (`9.5%` Kathbath, `49.0%` SPRING-INX r1), `11.4%` Svarah (`en-IN`), `31x` realtime on M4 Pro CPU (`q4`) | `56.0%` WER / `21.0%` CER (`kn`, `n=5`), `43.5%` mixed / `55.8%` native (`kn-en`, `n=10`), `60.9%` Latin recall, `1,007.74 MB` peak RSS, `0.136–0.191` RTF (`5–7x` realtime CPU) | `en-IN` (`Svarah` gated); `int8` vs `q4` accuracy delta; legal sign-off on Gemma Terms Sec 3.2 |
| **Faster-Whisper `small` INT8** | Multilingual Whisper supports Kannada (`kn`); CTranslate2 CPU INT8 optimization | `100.0%` WER, `207%–293%` CER (hallucination loops), `1.693–2.491` RTF, `707.77 MB` peak RSS | Fine-tuned Kannada Whisper (`vasista22` ports) and GPU CUDA INT8 |

---

## 5. Key Python 3.14 Compatibility Findings

1. **`faster-whisper==1.2.1` + `PyAV 19.1.0`:** `decode_audio(wav_path)` fails with `TypeError: open() got an unexpected keyword argument 'metadata_errors'`. Bypassed in benchmark by decoding 16 kHz mono WAV via stdlib `wave` to `float32` NumPy arrays (aligns with in-memory `STTProvider`).
2. **`hima_onnx.py` + `tokenizers 1.0.0`:** `Tokenizer.encode(...)` failed under `tokenizers-1.0.0` (`AttributeError`); pinning `tokenizers<1` (`0.23.3`) in isolated `hima_venv` resolved it cleanly.
3. **`cactus-compute==4.3.1`:** Works natively on Python `3.14` Windows x64 with `CACTUS_TELEMETRY=0` and `HF_HUB_OFFLINE=1`.

---

## 6. Recommendation & Next Steps

1. **Top Technical Candidate (Pending Legal Review & `en-IN` Benchmark):** **`Prahaladha/hima-asr-ONNX` (`q4`)** significantly outperformed both **Shruti Kannada** (`43.5%` vs `70.6%` mixed Kanglish WER; `60.9%` vs `39.1%` Latin code-switch recall) and **Faster-Whisper `small` INT8** (`100.0%` WER) while running **`5–7x` faster than real-time on CPU with zero PyTorch/CUDA** (`1.0 GB` peak RSS).
2. **Lowest-Footprint / Permissive Fallback:** **`udgamlabs/shruti-kannada`** (`Apache-2.0`, `93.7 MB` peak RSS, `0.08` RTF) remains attractive for ultra-constrained memory budgets, though its `70.6%` Kanglish WER requires cautious entity confirmation.
3. **Before Enabling Live STT Integration (Next Milestone):**
   - Complete **`en-IN` (`10` human-verified clips)** via authorized `ai4bharat/Svarah` access or consented local speaker recordings.
   - Expand **`kn` (`5 -> 10+`)** and **`kn-en`** across multiple distinct `recording_id`s and far-field / loan-domain utterances.
   - Obtain legal review of **Gemma Terms of Use (Section 3.2 Prohibited Use Policy)** for `Prahaladha/hima-asr-ONNX` before any commercial deployment.

---

## 7. Acquisition Pack Update & Provenance Register (2026-12-25)

Integrated the Day 7 Dataset Acquisition Pack script at [fetch_indic_diarbench.py](../../scripts/data/fetch_indic_diarbench.py) with line-by-line review and schema fixes:
- Fixed `get_audio_url()` to support `row["audio"]` returned as a **`list`** (`[{"src": "...", "type": "audio/wav"}]`) in the live Hugging Face Dataset Viewer API (in addition to `dict` and `str`).
- Preserved `raw_reference_text` alongside normalized `ground_truth` (`mixed`) and `ground_truth_native` (`native`) compatible with `nudisetu.stt.manifest.load_eval_manifest`.
- Added crop-interval boundary verification, observed Hub `dataset_revision` lookup, and `eval_status="needs_human_audio_review"` / `human_audio_verified=False` until listened to.

| Dataset / Subset | Source URL | Access Status | License | Date Checked | Observed Revision / Coverage | Audio Verified | Human Listening Verified |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`sarvamai/indic-diarbench`** (`Kannada/test`, new `data/eval/day7_public/`) | https://huggingface.co/datasets/sarvamai/indic-diarbench | Public (ungated) | `CC-BY-4.0` | `2026-12-25` | Revision `92877bad8aab6e598167d91c6ee02aa8ca6ede09`; all `89/89` rows inspected (`kn=40`, `kn-en=61` eligible recordings). Downloaded **`kn=10`** (`83.69s`, `10` distinct recordings: `6` In the wild, `3` Near field, `1` Far field, `10` `(rec, speaker)` pairs) & **`kn-en=10`** (`106.02s`, `10` distinct recordings: `8` In the wild, `2` Near field, `10` `(rec, speaker)` pairs); **`17` unique recordings union** | Yes (`16 kHz`, mono, PCM16, SHA-256 verified, `0` errors) | **Pending user review (`0/20`)** — checklist at `data/eval/day7_public/listening_review_checklist.csv` |
| **`sarvamai/indic-diarbench`** (`Kannada/test`, historical `data/eval/`) | https://huggingface.co/datasets/sarvamai/indic-diarbench | Public (ungated) | `CC-BY-4.0` | `2026-12-22` | Historical 15-clip benchmark (`kn=5`, `kn-en=10`, `1` recording `kannada_nf_001`) — **scores in Section 3 preserved unchanged** | Yes (`16 kHz`, mono, PCM16, `0` errors) | Pending user listening confirmation |
| **`ai4bharat/Svarah`** (`en-IN`) | https://huggingface.co/datasets/ai4bharat/Svarah | Gated (`HF_TOKEN` absent locally) | `CC-BY-4.0` | `2026-12-25` | `0/10` (awaiting user HF login & acceptance) | N/A | N/A |
| **`Mozilla Common Voice`** (Kannada read-speech fallback) | https://common-voice.github.io/common-voice-docs/en/datasets/ | Data Collective account required | Verify downloaded release (`CC0` for language sets) | `2026-12-25` | Not downloaded | N/A | N/A |
| **`auraCodes/indian-english-hindi-tts-60min`** | https://huggingface.co/datasets/auraCodes/indian-english-hindi-tts-60min | Public | `CC-BY-4.0` declared | `2026-12-25` | Exploratory smoke test only (`edited=false`, single NPTEL instructor; **not scored**) | N/A | No |
| **`BharathGaddam/tts-indian-dataset`** | https://huggingface.co/datasets/BharathGaddam/tts-indian-dataset | Public | `CC-BY-4.0` declared | `2026-12-25` | Exploratory smoke test only (Sarvam Saaras v3 ASR transcripts; **not scored**) | N/A | No |

### Live Re-Acquisition Completed (`2026-12-25`, NAT64/DNS64)
After network recovery, `fetch_indic_diarbench.py` hit Hugging Face's `300 MB` Parquet scan limit (`HTTP 422`) on `length=100` (and `length=10` at `offset=40`). Added **adaptive batch-size halving** (`10 -> 5`), SHA-256 checksums, `retrieved_at_utc`, and `listening_review_checklist.csv`, then successfully paged all **`89/89`** Kannada test rows and downloaded `20` validated distinct-recording clips (`status="downloaded_target_counts"`).

- **Historical benchmark preserved:** Previous 15-clip (`kannada_nf_001`) scores in Section 3 were **not** overwritten. Re-benchmarking the new 20 clips is intentionally deferred until human listening review (`listening_review_checklist.csv`) confirms transcript alignment and audible English speech.
- **No model promoted to production (`stt_enabled=False`).**
