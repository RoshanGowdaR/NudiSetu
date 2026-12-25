# Day 7 Model & Dataset Licensing, Telemetry & Security Review

**Date:** 2026-12-22  
**Project:** NudiSetu  
**Note:** This engineering review documents technical license metadata and code-inspection findings. **It is not legal advice**; final commercial/financial-services compliance sign-off requires qualified legal counsel.

---

## 1. STT Model Candidates

| Model | Repository | Declared License | Code / Security / Telemetry Audit | Commercial / Financial Review Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Shruti Kannada** (~56M, `29.7 MB` `.cact`) | `udgamlabs/shruti-kannada` | **Apache-2.0** (weights, Cactus Whistle architecture, `cactus-compute`) | `cactus-compute==4.3.1` enables anonymous usage telemetry by default (Supabase edge endpoint). **Verified disabled** at runtime via `CACTUS_TELEMETRY=0` (`_telemetry._enabled() == False`). Ran offline in network-disabled sandbox. | Permissive Apache-2.0 license; preserve attribution and check upstream training dataset notices (FLEURS/Kathbath/DiarBench `CC-BY-4.0`). |
| **Hima-ASR ONNX** (~0.46B, `q4` encoder + `int8` decoder, `~475 MB` ASR-only) | `Prahaladha/hima-asr-ONNX` (base: `Prahaladha/hima-asr`) | **`apache-2.0-and-gemma`** (dual license — see `NOTICE`) | Inspected `configuration_hima_asr.py`, `modeling_hima_asr.py`, `decide/decide.py`, and `hima_onnx.py` prior to execution. Regex scan found **zero** `urllib`/`requests`/`httpx`/`socket`/`subprocess`/`eval`/`exec`/`pickle`/telemetry calls. When passed a local folder + `HF_HUB_OFFLINE=1`, `hima_onnx.py` performs zero network calls. `trust_remote_code=True` **not required** for ONNX runtime path. | **Dual license restriction:** Hima's own code/projector + Qwen3-ASR-1.7B audio encoder are **Apache-2.0**, **but the text decoder is initialized from Gemma 3 270M**, making it a *Model Derivative* under **Gemma Terms of Use** (`ai.google.dev/gemma/terms`), including **Section 3.2 Prohibited Use Policy** (`ai.google.dev/gemma/prohibited_use_policy`). Mandatory legal review required before commercial/financial deployment (confirm automated-credit-decision guardrails — NudiSetu keeps "CODE DECIDES. LLM SPEAKS."). |
| **Faster-Whisper `small` INT8** (~244M, `~461 MB`) | `SYSTRAN/faster-whisper` (`Systran/faster-whisper-small`) | **MIT** (`faster-whisper` + OpenAI Whisper base weights) | Pure binary `cp314-win_amd64` wheels (`ctranslate2==4.9.4`, `onnxruntime==1.32.0`, `av==19.1.0`). Local CTranslate2 inference; zero telemetry once downloaded. | Permissive MIT license; straightforward commercial review. |
| **AI4Bharat IndicConformer 120M ONNX** (`kn/model.onnx`, `493 MB`) | `trysem/indicconformer-120m-onnx` (upstream: `AI4Bharat/IndicConformerASR`) | **MIT** (upstream AI4Bharat repo & weights); **`CC-BY-4.0`** (on `trysem` community ONNX repo card) | Not executed in Day 7. Upstream NeMo stack requires Python 3.10 custom `AI4Bharat/NeMo` fork (incompatible with `.venv` Python 3.14). Community CTC-only ONNX export outputs Kannada script only (no Latin English code-switching). | Upstream MIT permissive; `CC-BY-4.0` attribution applies if using the `trysem` export. Verify export integrity against upstream checkpoints before production use. |

---

## 2. Evaluation Datasets

| Dataset | Language Category | Access / Gating | Declared License | Day 7 Usage Decision |
| :--- | :--- | :--- | :--- | :--- |
| **`sarvamai/indic-diarbench`** (`Kannada`, `test`) | `kn` (pure Kannada) & `kn-en` (Kanglish code-switched) | Ungated (`gated=False`) | **CC-BY-4.0** (human-annotated, time-aligned, dual native + Romanized English transcripts) | **USED** — sliced 5 pure `kn` + 10 `kn-en` non-overlapping near-field utterances into git-ignored `data/eval/` (zero PII, zero customer data). Attribution: Mehendale et al., 2026 (`arXiv:2607.23808`). |
| **`ai4bharat/Svarah`** | `en-IN` (Indian-accented English) | Gated (`gated=auto`, HF login & term acceptance required) | **CC-BY-4.0** | **NOT fetched automatically** — gating was not bypassed. |
| **`Bhargav0044/svarah1`** | `en-IN` (unofficial mirror) | Ungated | **No license declared** in repo card | **REJECTED** — will not pull from an untagged third-party mirror to bypass gating on `ai4bharat/Svarah`. |
| **`skbose/indian-english-nptel-test`** | `en-IN` (NPTEL mirror) | Ungated | **No license declared** in repo card | **REJECTED** — license absent on mirror card (official `AI4Bharat/NPTEL2020` on Zenodo is `CC-BY-4.0`). |
| **`google/fleurs`** (`en_us`) | US English | Ungated | **CC-BY-4.0** | **NOT substituted** for Indian English (`en-IN`). Also `datasets-server` hit 300 MB Parquet scan limit. |
| **`Prahaladha/hima-asr` `decide/demos/*.mp3`** | Acted demo clips | Ungated | `apache-2.0-and-gemma` | **REJECTED** — README notes caller demos use synthetic voices; excluded from human benchmark. |
| **`Mozilla Common Voice`** (`kn` / `en`) | Supplementary read speech | Mozilla Data Collective account required | Release-specific (`CC0` typical for language datasets) | **OPTIONAL BACKUP** — keep read speech separate from conversational Indic DiarBench; only use `en-IN` if explicit India accent metadata exists. Observe no-speaker-identification condition. |
| **`auraCodes/indian-english-hindi-tts-60min`** | `en-IN` lecture clips | Public | `CC-BY-4.0` declared | **EXPLORATORY ONLY** — displayed clips are from one NPTEL instructor with `edited=false`; do **not** use for WER/CER scoring without human verification. |
| **`BharathGaddam/tts-indian-dataset`** | `en-IN` clips | Public | `CC-BY-4.0` declared | **EXPLORATORY ONLY** — transcripts generated by Sarvam Saaras v3 ASR; do **not** use for WER/CER scoring without human correction. |
| **`praneeetha/tts-indian-languages`** | `en-IN` clips | Public | `CC-BY-4.0` declared | **EXPLORATORY ONLY** — transcripts generated by Sarvam Saaras v3 ASR; do **not** use for WER/CER scoring without human correction. |

### Authorized `ai4bharat/Svarah` Access Check (`2026-12-25`)
- Checked local environment without printing secrets: `HF_TOKEN_ENV_SET=False`, `HUGGING_FACE_HUB_TOKEN_SET=False`, `HF_TOKEN_FILE_EXISTS=False`.
- No bypass or unauthorized mirror used; `en-IN` stays `0/10` until the user signs into Hugging Face in a browser, accepts dataset conditions, and authenticates locally.

---

## 3. Repository & Privacy Exclusions

- Model weights (`models/asr/experimental/*`, `*.cact`, `*.onnx`, `*.bin`, `*.safetensors`) are excluded via `.gitignore`.
- Downloaded `CC-BY-4.0` WAV slices and `data/eval/manifest.json` / `data/eval/results/*.json` live strictly inside git-ignored `data/eval/`.
- Only `configs/stt_eval_manifest.template.json` (empty placeholder schema with zero audio/PII/fabricated transcripts) is tracked in Git.
- Zero secrets, API keys, virtual environments (`shruti_venv/`, `hima_venv/`, `fw_venv/`), or customer recordings exist in the repository.
