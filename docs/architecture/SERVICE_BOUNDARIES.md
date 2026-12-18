# Service Boundaries & Component Responsibilities: NudiSetu

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-23  
**Status:** Approved Architectural Baseline  

---

## 1. Domain Service Boundaries

NudiSetu decomposes voice intelligence into cleanly partitioned service boundaries, preventing coupling between high-throughput streaming audio and transactional financial policy state.

```
┌────────────────────────────────────────────────────────────────────────┐
│                        SERVICE TOPOLOGY MATRIX                         │
├──────────────────────┬───────────────────────┬─────────────────────────┤
│ Service Domain       │ Primary Protocol      │ State Mutability        │
├──────────────────────┼───────────────────────┼─────────────────────────┤
│ Audio Gateway        │ WebSocket (Binary)    │ Transient In-Memory     │
│ STT Service          │ In-Process / CTranslate│ Stateless per Utterance │
│ Policy Engine        │ Pure Python Functions │ Stateless Deterministic │
│ Conversation Manager │ Async Event Loop      │ Session-Scoped State    │
│ LLM Gateway          │ HTTP / In-Process IPC │ Stateless per Turn      │
│ Response Guard       │ Synchronous Interceptor│ Stateless Strict Filter │
│ TTS Service          │ Streaming Audio Pipe  │ Stateless Audio Chunks  │
│ Persistence Layer    │ Async SQL (PostgreSQL)│ ACID Durable Storage    │
└──────────────────────┴───────────────────────┴─────────────────────────┘
```

---

## 2. Component Responsibilities & Interface Specifications

### 2.1 Streaming Audio Gateway (`nudisetu.audio`)
- **Responsibilities:**
  - Ingest binary PCM audio frames from browser simulator or telephony trunk via WebSocket.
  - Standardize all audio formats to internal canonical representation: **16 kHz, 16-bit Linear PCM, Mono**.
  - Execute Voice Activity Detection (VAD) using Silero VAD to detect speech start and speech endpointing.
  - Coordinate client-side or server-side interruption: upon detection of user speech during agent audio playback, immediately emit cancellation signals to the TTS streamer and client audio buffer.
- **Data Ownership:** Owns short-lived, in-flight circular audio ring buffers. Never writes audio buffers to disk.

### 2.2 Speech Recognition Service (`nudisetu.stt`)
- **Responsibilities:**
  - Transcribe audio speech chunks into raw multilingual text (Kannada, English, Kanglish).
  - Apply custom vocabulary prompting for Kannada financial lexicon.
  - Execute Kannada numeral and currency entity normalization (converting spoken Kannada numbers into standardized numeric values).
- **Communication Boundary:** Invoked via asynchronous queue or direct function call from the Audio Gateway.
- **Failure Handling:** If STT fails to transcribe or confidence drops below threshold, emits `STT_LOW_CONFIDENCE` event to the Conversation Manager.

### 2.3 Deterministic Policy Engine (`nudisetu.policy`)
- **Responsibilities:**
  - Execute pure mathematical evaluations for Personal Loans (FOIR, Available EMI capacity, salary band routing).
  - Execute Business Loan vintage, turnover, and Average Daily Balance (ADB) validations.
  - Execute Home Loan property document verification and indicative LTV ratio checks.
  - Assign deterministic internal screening statuses (`qualified_for_initial_screening`, `needs_more_information`, etc.).
- **Data Ownership:** Completely stateless. Consumes immutable applicant profile payloads and returns immutable decision structures.

### 2.4 Conversation & State Management (`nudisetu.conversation`)
- **Responsibilities:**
  - Maintain the active dialogue state machine (welcome, loan_selection, income_gathering, existing_debt, confirmation, screening_result, checklist_dispatch, handover).
  - Track conversation context, entity history, and dynamic user corrections (negation and replacement).
  - Enforce single-question conversational cadence.
  - Construct strict prompt instructions for the local LLM.
- **Data Ownership:** Owns session state during the active call.

### 2.5 Local LLM Speech Gateway (`nudisetu.llm`)
- **Responsibilities:**
  - Generate natural, empathetic, vernacular conversational phrasing in Kannada/English based solely on instructions provided by the Conversation Manager.
  - Execute secondary structured entity extraction from complex user turns.
  - Formulate conversational repair responses when applicant input is contradictory or ambiguous.
- **Strict Boundary:** The LLM receives state, never mutates state directly. It cannot calculate numbers or formulate business rules.

### 2.6 Output Response Guard (`nudisetu.conversation.guard`)
- **Responsibilities:**
  - Inspect generated text before it reaches the speech synthesis pipeline.
  - Enforce anti-hallucination rules: verify that the generated utterance does not contain unapproved interest rates, approval guarantees, or deviations from policy.
  - Redact sensitive PII tokens (detect and scrub account numbers, Aadhaar patterns).
  - Enforce safe fallback: if an unapproved claim or malformed text is detected, drop the LLM output and substitute a deterministic approved phrase.

### 2.7 Text-to-Speech Service (`nudisetu.tts`)
- **Responsibilities:**
  - Synthesize approved text into 16 kHz or 24 kHz PCM audio using local acoustic models.
  - Stream synthesized audio chunks incrementally to the Audio Gateway to minimize time-to-first-audio.
  - Respond instantaneously to interruption signals by purging synthesis queues.

### 2.8 Persistence & CRM Service (`nudisetu.storage` & `nudisetu.crm`)
- **Responsibilities:**
  - Persist finalized lead records, structured applicant parameters, screening decisions, and redacted audit transcripts to PostgreSQL.
  - Trigger WhatsApp / SMS document checklist dispatches.
  - Queue lead cases for human loan officer review and callback assignment.

---

## 3. Failure Handling & Circuit Breaker Architecture

```
                  ┌────────────────────────────────────────┐
                  │          Audio / STT Timeout           │
                  │              (> 2000 ms)               │
                  └───────────────────┬────────────────────┘
                                      │
                                      ▼
                  ┌────────────────────────────────────────┐
                  │        Circuit Breaker Tripped         │
                  └───────────────────┬────────────────────┘
                                      │
         ┌────────────────────────────┴────────────────────────────┐
         ▼                                                         ▼
┌─────────────────────────────────┐       ┌─────────────────────────────────┐
│     Play Pre-Synthesized        │       │   Emit Session Event:           │
│     Cached Fallback Audio       │       │   'system_fallback_triggered'   │
│  "Could you please repeat that?"│       │   (Flag for manual triage)      │
└─────────────────────────────────┘       └─────────────────────────────────┘
```

1. **STT Timeout / Failure:** If speech recognition exceeds 2,000 ms or crashes, system plays a pre-synthesized audio prompt: *"Kshamisi, nimage kelisallilla. Innomme heltheera?"* (Excuse me, I couldn't hear you clearly. Could you repeat that?).
2. **LLM Timeout / Failure:** If the local LLM exceeds 1,500 ms for first token generation, the system bypasses the LLM and emits a deterministic scripted dialogue prompt for the active questionnaire state.
3. **Database Unavailability:** If PostgreSQL connection fails, session state is buffered in an encrypted local disk spool until database connectivity resumes.
