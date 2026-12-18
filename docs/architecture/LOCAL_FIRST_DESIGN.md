# Local-First Architecture & Privacy Design: NudiSetu

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-23  
**Status:** Approved Architectural Baseline  

---

## 1. Why Local-First Architecture is Mandatory

In retail financial services and banking within India, conversational voice intelligence requires stringent regulatory compliance, customer data privacy, and deterministic reliability.

### 1.1 Data Architecture & Regulatory Context
NudiSetu employs a local-first data architecture. Applicable legal, regulatory, financial-institution and privacy requirements must be validated by authorized compliance and legal stakeholders.

Keeping customer voice audio, salary disclosures, loan requirements, and personal dialogue on-premises ensures that data processing remains within the institution's self-hosted infrastructure boundary, avoiding unnecessary third-party cloud transmission while formal compliance validation is conducted.

### 1.2 Deterministic Latency & Zero External Dependency
External cloud APIs introduce unpredictable network jitter, rate limiting, and variable queueing delays. An on-premises, local-first inference pipeline provides deterministic turn-taking latency ($\approx 500\text{--}600\text{ ms}$ p90) unaffected by public internet congestion or cloud service outages.

### 1.3 Cost Predictability
Voice-based lead qualification at scale involves thousands of minutes of audio daily. Paying per-minute or per-token fees to proprietary cloud providers creates escalating operational costs. Running quantized models on dedicated local hardware reduces marginal call costs to near zero.

---

## 2. Workstation Execution Profile (Windows 11 / RTX 3050 6 GB)

The audited workstation features an NVIDIA GeForce RTX 3050 Laptop GPU with 6,144 MiB VRAM and 16 GB system RAM. Operating within this hardware envelope requires explicit resource engineering.

```
┌────────────────────────────────────────────────────────────────────────┐
│                   RTX 3050 6 GB VRAM BUDGET ENVELOPE                    │
│                                                                        │
│   [STT] Faster-Whisper INT8        : ~1,100 MiB (18%)                  │
│   [LLM] Qwen 2.5 3B/7B Q4_K_M GGUF : ~3,100 MiB (50%)                  │
│   [TTS] Piper / FastSpeech2 ONNX   : ~  750 MiB (12%)                  │
│   [CUDA Context & System Buffers]  : ~  600 MiB (10%)                  │
│   [Safety Headroom / Margin]       : ~  594 MiB (10%)                  │
│                                                                        │
│   Total Physical VRAM              :  6,144 MiB (100%)                 │
└────────────────────────────────────────────────────────────────────────┘
```

### 2.1 Model Selection & Quantization Strategy
1. **Speech Recognition (STT):**
   - **Model:** Faster-Whisper Small / Medium or IndicWav2Vec CTC Kannada.
   - **Quantization:** INT8 / FP16 via CTranslate2.
   - **Execution:** CUDA-accelerated with beam size 1 for maximum throughput and minimum latency.
2. **Dialogue & Entity Processing (LLM):**
   - **Model:** Qwen 2.5 3B-Instruct or 7B-Instruct (outstanding multilingual Indic/Kannada performance).
   - **Quantization:** Q4_K_M (4-bit medium quantization) in GGUF format via `llama.cpp` server.
   - **Context Window:** Capped strictly at 2,048 tokens to minimize KV cache VRAM footprint ($\approx 250\text{ MiB}$).
3. **Speech Synthesis (TTS):**
   - **Model:** Piper TTS or FastSpeech2 ONNX model trained on Kannada voice datasets.
   - **Quantization:** FP32/FP16 on ONNX Runtime GPU or high-speed multi-threaded CPU execution.

---

## 3. Data Privacy & Zero-Leakage Guarantees

1. **Zero External API Calls:** The core voice inference loop (audio ingestion, VAD, STT, dialogue management, policy calculation, and TTS) makes zero outbound internet requests.
2. **Audio Ephemerality:** Raw audio buffers are processed purely in RAM in transient circular buffers. No raw customer audio files are written to disk unless explicit debug audio logging is intentionally enabled with synthetic test fixtures.
3. **Synthetic Development Data:** All tests and local development fixtures use synthetic dummy profiles (e.g., fictitious salaries, synthetic names, simulated bank balances).
4. **PII Masking at Ingestion:** If an applicant inadvertently speaks an identifier (such as a 12-digit number sequence resembling Aadhaar), the Output Response Guard and STT normalizer mask the token as `[REDACTED_NUMERIC]` before session persistence.

---

## 4. Production Evolution & Scaling Path

- **Development Stage (Current):** Standalone local workstation running FastAPI, llama.cpp, Faster-Whisper, and local PostgreSQL container.
- **Enterprise Edge Deployment:** Rackmount edge appliances (e.g. NVIDIA RTX 4000 Ada / RTX 4090 24 GB or dual L4 GPUs) running Ubuntu Linux / Docker Swarm with GPU passthrough, supporting 8–16 simultaneous concurrent voice qualification calls per node.
- **Telephony Ingestion:** Direct SIP trunking via local FreeSWITCH or Asterisk server interfacing with regional telecom PRI / SIP providers.
