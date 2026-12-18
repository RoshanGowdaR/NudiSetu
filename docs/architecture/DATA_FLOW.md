# Real-Time Data Flow & Sequence Architecture: NudiSetu

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-23  
**Status:** Approved Architectural Baseline  

---

## 1. End-to-End Voice Turn Sequence

The following sequence diagram details the real-time data flow for a single conversational turn, from incoming audio capture to synthesized voice delivery.

```mermaid
sequenceDiagram
    autonumber
    actor Customer as Applicant (Browser / Phone)
    participant AG as Audio Gateway (FastAPI)
    participant VAD as Voice Activity Detector
    participant STT as Faster-Whisper (CUDA)
    participant SM as Conversation State Machine
    participant PE as Deterministic Policy Engine
    participant LLM as Local LLM Gateway
    participant Guard as Output Response Guard
    participant TTS as Neural TTS (Piper)
    participant DB as PostgreSQL 16

    Customer->>AG: Continuous Audio Stream (16 kHz PCM over WebSocket)
    AG->>VAD: Audio Chunk Frame Processing (20 ms window)
    Note over VAD: Detects user speech termination (300 ms silence)
    VAD-->>AG: Speech End Segment Boundary Event
    AG->>STT: Submit Audio Chunk for Transcription
    Note over STT: CTranslate2 INT8 GPU Inference
    STT-->>SM: Raw Transcription & Normalized Text
    
    Note over SM: Update Session Context & Check Negation/Corrections
    SM->>PE: Evaluate Financial Parameters (FOIR / Vintage / ADB)
    Note over PE: Compute Mathematical Decision ("CODE DECIDES")
    PE-->>SM: Return Deterministic Screening Result & Target Action

    SM->>LLM: Dispatch Guarded Dialogue Prompt & Required Goal
    Note over LLM: Synthesize Vernacular Kannada/Kanglish Utterance
    LLM-->>Guard: Stream Generated Text Tokens
    
    Note over Guard: Check Policy Hallucination, PII, & Prohibited Promises
    alt Output Validated
        Guard->>TTS: Forward Approved Text Clause
    else Output Violates Rules
        Note over Guard: Drop LLM text, substitute Predefined Scripted Prompt
        Guard->>TTS: Forward Deterministic Approved Text
    end

    TTS->>AG: Stream Synthesized Audio Chunks (100 ms buffers)
    AG->>Customer: Play Audio Response to Applicant
    SM-)DB: Asynchronously Log State Transition & Audit Event
```

---

## 2. Dynamic Negation & Correction Flow

When an applicant corrects previously provided information, the system applies deterministic precedence to the most recent statement while retaining historical audit context:

```
[Customer Utterance] ──> "Actually, not 40,000... my in-hand salary is 45,000."
                                    │
                                    ▼
[Entity Parser]     ──> Detects Negation Marker ("not 40,000") & Correction Target ("45,000")
                                    │
                                    ▼
[State Manager]     ──> 1. Invalidate previous `salary` value (₹40,000)
                        2. Assign new `salary` value (₹45,000)
                        3. Set flag `requires_confirmation = true`
                                    │
                                    ▼
[Policy Engine]     ──> Re-calculate Available EMI with updated base salary:
                        Base Salary = ₹45,000 (Tier 2: 70% FOIR ceiling)
                                    │
                                    ▼
[Agent Response]    ──> "Understood. Updating your monthly salary to forty-five thousand rupees."
```

---

## 3. Conversational Interruption & Barge-In Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Customer as Applicant
    participant AG as Audio Gateway
    participant VAD as Voice Activity Detector
    participant TTS as Neural TTS Streamer

    Note over Customer,TTS: Agent is currently playing audio response...
    Customer->>AG: User begins speaking ("Wait, listen...")
    AG->>VAD: Analyze incoming audio chunk
    VAD-->>AG: SPEECH_DETECTED (Barge-in trigger)
    AG->>TTS: EMIT CANCEL_PLAYBACK_EVENT
    Note over TTS: Immediately purge synthesis queues & discard buffered frames
    AG-->>Customer: Silence agent audio output (<80 ms latency)
    Note over AG: Transition to customer listening state
```

---

## 4. Document Checklist & Handover Data Flow

Once preliminary qualification completes or an applicant requests a loan specialist:

1. **State Machine Completion:** State transitions to `qualification_complete` or `human_handover_requested`.
2. **Payload Compilation:** Policy engine generates the exact document checklist based on applicant parameters (e.g., salary $\ge ₹20,000 \rightarrow$ 3 months pay slips + bank statements; or business loan $\rightarrow$ GST + Udyam + 12 months bank statements).
3. **Out-of-Band Dispatch:** Notification service triggers an asynchronous webhook to the messaging adapter (WhatsApp / SMS) containing a secure document upload portal link.
4. **CRM Lead Creation:** An encrypted lead object is saved to PostgreSQL containing:
   - Applicant phone number (masked in logs).
   - Preliminary screening outcome (`qualified_for_initial_screening`, `needs_more_information`, etc.).
   - Key computed financial metrics (FOIR %, Available EMI capacity).
   - Full redacted transcript for the human loan officer's review.
