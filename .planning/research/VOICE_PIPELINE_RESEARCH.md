# Voice Pipeline Research & Latency Budget (RTX 3050 6 GB VRAM)

**Date:** 2026-11-23  
**Domain:** Real-Time Multilingual Speech AI for Financial Services  

---

## 1. Latency Budget Analysis (Target: 500–600 ms p90)

To achieve conversational fluid turn-taking without awkward pauses, the pipeline latency from the end of user speech to the start of agent audio playback must be tightly partitioned:

| Stage | Component | Target Latency (p50) | Target Latency (p90) | Implementation Strategy |
| :--- | :--- | :--- | :--- | :--- |
| **1. VAD & Endpointing** | Silero VAD / WebRTC VAD | 30 ms | 60 ms | Trailing silence window of ~300 ms with streaming audio chunk evaluation (20 ms frames). |
| **2. Audio Streaming & Buffering** | WebSocket Gateway (FastAPI) | 10 ms | 20 ms | Binary WebSocket transport with linear PCM 16-bit mono 16 kHz. |
| **3. Speech-to-Text (STT)** | Faster-Whisper int8 / Kannada CTC | 120 ms | 200 ms | CTranslate2 GPU execution with KV-caching or CTC beam search for fast first-pass decoding. |
| **4. State & Policy Engine** | Deterministic Python Engine | 5 ms | 10 ms | In-memory finite state machine (FSM); zero network I/O during conversation turn. |
| **5. LLM Prompting & First Token** | Quantized 4-bit local LLM (Qwen/Llama) | 120 ms | 180 ms | Streaming token generation via llama.cpp server; begin TTS synthesis immediately upon first completed clause. |
| **6. Output Response Guard** | Regex / Token Validator | 2 ms | 5 ms | High-speed semantic and regex rule checking on LLM token stream. |
| **7. Text-to-Speech (TTS)** | Piper TTS / FastSpeech2 ONNX | 60 ms | 100 ms | Streaming chunked mel-spectrogram and vocoder generation. |
| **8. Audio Output Buffering** | Client audio ring buffer | 10 ms | 25 ms | Web Audio API playback queue starting on arrival of initial 100 ms chunk. |
| **Total Turn Latency** | **End-to-End** | **~357 ms** | **~600 ms** | **Achievable within target window on RTX 3050.** |

---

## 2. VRAM Allocation Breakdown (Total Budget: 6,144 MiB)

| Component | Technology Candidate | Precision / Quant | Target VRAM Usage | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **STT Engine** | Faster-Whisper Small / Medium | INT8 / FP16 | ~1,000–1,200 MiB | CTranslate2 engine on CUDA. |
| **LLM Engine** | Qwen 2.5 3B / 7B or Llama 3.2 3B | Q4_K_M (GGUF) | ~2,500–3,200 MiB | Context length capped at 2048 tokens; KV cache quantized. |
| **TTS Engine** | Piper TTS (Kannada/English) | ONNX FP32 / FP16 | ~600–800 MiB | Low-footprint VITS architecture. |
| **OS & CUDA Buffers** | System & PyTorch context | — | ~600 MiB | Mandatory headroom to prevent out-of-memory driver crashes. |
| **Total Allocated** | | | **~4,700–5,800 MiB** | **Fits within 6,144 MiB physical VRAM.** |

---

## 3. Multilingual Kannada & Kanglish Modeling Strategies

1. **Acoustic Challenges:** Kannada features retroflex consonants, dental stops, and geminates. Standard English Whisper models struggle with code-switched Kanglish (e.g. *"Nange personal loan beku, interest rate eshtu?"*).
2. **Vocabulary Customization:** CTranslate2 / Faster-Whisper allows initial prompt biasing (`prompt="ಕನ್ನಡ, personal loan, salary, EMI, CIBIL, Aadhaar, PAN"`), substantially boosting financial entity recall.
3. **Phonetic Normalization:** Number parsing in Kannada (ಒಂದು ಲಕ್ಷ, ಇಪ್ಪತ್ತು ಸಾವಿರ) must be converted deterministically to integer amounts (₹1,00,000, ₹20,000) by a dedicated numerical normalizer before passing values to the policy engine.
