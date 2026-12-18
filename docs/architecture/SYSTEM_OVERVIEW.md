# System Architecture Overview: NudiSetu

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-23  
**Status:** Approved Architectural Baseline  

---

## 1. High-Level Architectural Vision

NudiSetu is engineered as a modular, local-first conversational voice intelligence platform. It processes spoken Kannada, English, and Kanglish through an ultra-low-latency pipeline running on self-hosted infrastructure, eliminating external cloud API dependencies for customer voice data and private financial records.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                CLIENT / INTERACTION TIER                                │
│                                                                                        │
│   ┌───────────────────────────────┐                  ┌──────────────────────────────┐  │
│   │   Browser Audio Simulator     │                  │   Future Telephony Adapter   │  │
│   │   (Web Audio API / React)     │                  │   (SIP / FreeSWITCH / Asterisk)│ │
│   └───────────────┬───────────────┘                  └──────────────┬───────────────┘  │
└───────────────────┼─────────────────────────────────────────────────┼──────────────────┘
                    │ Linear PCM Audio Stream (WebSocket)             │ 8 kHz PCM
                    ▼                                                 ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                STREAMING AUDIO GATEWAY                                 │
│                                                                                        │
│   ┌────────────────────────────────────────────────────────────────────────────────┐   │
│   │  FastAPI Asynchronous Gateway                                                  │   │
│   │  • Audio Chunk Resampling (8 kHz / 48 kHz -> 16 kHz Mono PCM)                   │   │
│   │  • Voice Activity Detection (Silero VAD) & Frame Boundary Detection             │   │
│   │  • Bidirectional WebSocket Session Coordinator                                │   │
│   │  • Real-time Client Interruption (Barge-in) Controller                          │   │
│   └───────────────────────────────────────┬────────────────────────────────────────┘   │
└───────────────────────────────────────────┼────────────────────────────────────────────┘
                                            │ Speech Audio Frames
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              SPEECH RECOGNITION TIER (STT)                              │
│                                                                                        │
│   ┌────────────────────────────────────────────────────────────────────────────────┐   │
│   │  Multilingual STT Engine (Faster-Whisper / CTranslate2 on CUDA)                │   │
│   │  • Kannada, English, Kanglish Streaming Transcription                           │   │
│   │  • Contextual Vocabulary Biasing (Financial entities, Lakhs, Crores, EMIs)    │   │
│   │  • Kannada Phonetic & Number Normalizer (ಕನ್ನಡ ಅಂಕಿ -> Numeric Currency)      │   │
│   └───────────────────────────────────────┬────────────────────────────────────────┘   │
└───────────────────────────────────────────┼────────────────────────────────────────────┘
                                            │ Normalized Text & Utterance Context
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                          INTELLIGENCE & POLICY CORE ("CODE DECIDES")                   │
│                                                                                        │
│   ┌───────────────────────────────────────┐  ┌──────────────────────────────────────┐  │
│   │   Deterministic Dialogue State Machine │  │   Deterministic Policy Engine        │  │
│   │   • Questionnaire Flow Controller     │  │   • FOIR & Available EMI Engine      │  │
│   │   • Entity Memory & Correction Tracker│◄─┤   • Business Vintage & Balance Check │  │
│   │   • Single-turn Cadence Enforcer      │  │   • Home Loan LTV & Khata Validator  │  │
│   │   • Handover & Callback Scheduler     │  │   • Internal Screening Classifier    │  │
│   └───────────────────┬───────────────────┘  └──────────────────────────────────────┘  │
│                       │ Guarded Prompt & Target Action Payload                         │
│                       ▼                                                                │
│   ┌────────────────────────────────────────────────────────────────────────────────┐   │
│   │   Local LLM Speech Interface (llama.cpp / Ollama - Qwen 2.5 4-bit)             │   │
│   │   • Vernacular Kannada/Kanglish Dialogue Synthesis                              │   │
│   │   • Structured Entity Extraction (secondary validation)                        │   │
│   │   • Conversational Repair Generation                                           │   │
│   └───────────────────────────────────────┬────────────────────────────────────────┘   │
│                                           │ Generated Speech Text Stream               │
│                                           ▼                                            │
│   ┌────────────────────────────────────────────────────────────────────────────────┐   │
│   │   Output Response Guard                                                        │   │
│   │   • Policy Hallucination Detection (Blocks unauthorized approval promises)     │   │
│   │   • Financial Rate & Number Verifier                                           │   │
│   │   • PII Redaction Filter                                                       │   │
│   │   • Deterministic Fallback Dispatcher                                          │   │
│   └───────────────────────────────────────┬────────────────────────────────────────┘   │
└───────────────────────────────────────────┼────────────────────────────────────────────┘
                                            │ Validated Synthesizable Text
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              SPEECH SYNTHESIS TIER (TTS)                               │
│                                                                                        │
│   ┌────────────────────────────────────────────────────────────────────────────────┐   │
│   │  Local Neural TTS Engine (Piper TTS / FastSpeech2 ONNX)                        │   │
│   │  • Kannada & Indian English Acoustic Synthesis                                │   │
│   │  • Streaming Audio Chunk Delivery (100 ms buffers)                             │   │
│   │  • Instant Barge-in Cancellation Flusher                                       │   │
│   └───────────────────────────────────────┬────────────────────────────────────────┘   │
└───────────────────────────────────────────┼────────────────────────────────────────────┘
                                            │ Synthesized PCM Audio Return Stream
                                            ▼ (WebSocket)
                                  [Client Audio Output]
                                            │
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                             PERSISTENCE & OPERATIONS TIER                              │
│                                                                                        │
│   ┌───────────────────────────────────────┐  ┌──────────────────────────────────────┐  │
│   │   Self-Hosted PostgreSQL 16            │  │   Operations & Handover Console      │  │
│   │   • Scoped Lead Records               │  │   • Real-Time Queue Monitor (React)  │  │
│   │   • Redacted Audit Transcripts        │  │   • Human Loan Officer Transfer Desk │  │
│   │   • Deterministic Qualification Logs  │  │   • WhatsApp Checklist Dispatcher    │  │
│   └───────────────────────────────────────┘  └──────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Core Architectural Pillars

### 2.1 "Code Decides. LLM Speaks."
The system isolates the cognitive strengths of Large Language Models (empathy, language comprehension, conversational repair) from deterministic calculation and compliance logic. Loan qualifications are calculated exclusively via pure, mathematically verifiable Python functions with zero neural network ambiguity.

### 2.2 Local-First & Hardware-Conscious
The entire stack is designed to execute locally within the hardware boundary of an NVIDIA RTX 3050 (6 GB VRAM) and 16 GB host RAM. Inference operations are tightly quantized and memory-budgeted to prevent CUDA out-of-memory driver crashes.

### 2.3 Strict Privacy Boundary
Voice signals and customer financial disclosures remain inside the self-hosted network boundary. No raw audio, unmasked transcripts, or customer PII are transmitted to external commercial cloud providers.
