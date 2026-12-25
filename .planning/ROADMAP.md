# Product Roadmap: NudiSetu

## Milestone 1: Engineering Foundation & Architecture Baseline (Day 1 — Complete)
- **Goal:** Verify host environment, establish project planning, define architectural boundaries, formulate baseline business rules and project hygiene.
- **Phases:**
  - [x] Phase 1.1: Workspace verification & Git isolation check.
  - [x] Phase 1.2: Host hardware and runtime environment audit.
  - [x] Phase 1.3: GSD project initialization and state baseline.
  - [x] Phase 1.4: Detailed requirements documentation & business rule specification.
  - [x] Phase 1.5: System architecture design, data flow, ADR-0001, and ADR-0002.
  - [x] Phase 1.6: Repository foundation directory structure and project hygiene.
  - [x] Phase 1.7: Code review, database strategy docs, and Day 1 comprehensive engineering report.
- **Completion Criteria:** All foundational documentation, directory scaffolding, `.gitignore`, `.env.example`, and architectural decision records committed and reviewed.

---

## Milestone 2: Backend & PostgreSQL Foundation (Day 2 — Complete)
- **Goal:** Establish the first operational FastAPI backend service and local PostgreSQL 16 database foundation.
- **Phases:**
  - [x] Phase 2.1: Python 3.14 runtime validation & `.venv` virtual environment initialization.
  - [x] Phase 2.2: Local PostgreSQL 16 Docker Compose configuration (`docker-compose.yml`, health checks, resource capping).
  - [x] Phase 2.3: Asynchronous database access layer (`src/nudisetu/storage/database.py` with SQLAlchemy 2.x and asyncpg).
  - [x] Phase 2.4: Alembic async migration configuration & baseline migration generation.
  - [x] Phase 2.5: FastAPI application setup with `/health/live` and `/health/ready` endpoints.
  - [x] Phase 2.6: Automated test suite (16 unit tests passed, 2 integration tests verified).
  - [x] Phase 2.7: PostgreSQL container launch, `alembic upgrade head` migration execution, and live integration test lifecycle fix (18/18 tests passed).
- **Completion Criteria:** Operational local FastAPI server, health check endpoints verifying database connectivity, baseline Alembic migration, and automated test suite.

---

## Milestone 3: Core Business Database & Customer Management Foundation (Day 3 — Complete)
- **Goal:** Build the complete business data layer in PostgreSQL 16 with SQLAlchemy 2.0 ORM models, Pydantic v2 validation schemas, Alembic migrations, and comprehensive integration testing.
- **Phases:**
  - [x] Phase 3.1: SQLAlchemy 2.0 declarative models for all 15 business tables (`customers`, `customer_consents`, `leads`, `loan_applications`, `personal_loan_details`, `business_loan_details`, `home_loan_details`, `voice_sessions`, `session_events`, `qualification_decisions`, `document_checklists`, `document_checklist_items`, `callback_requests`, `human_handovers`, `audit_events`).
  - [x] Phase 3.2: Pydantic v2 request/response and entity schemas with strict domain enums, decimal bounds, and zero-PII exposure.
  - [x] Phase 3.3: Alembic migration generation (`d9635985dfe7_create_core_business_schema.py`) and topological application to running PostgreSQL 16 container.
  - [x] Phase 3.4: Automated unit test suite (39 tests: schema validation, model instantiation, naming conventions, negative amount rejection).
  - [x] Phase 3.5: Real PostgreSQL 16 integration test suite (13 tests: unique constraints, FK cascade, CHECK constraints, exact NUMERIC(12,2) decimal precision, transaction rollback guarantee).
  - [x] Phase 3.6: Live FastAPI service verification (`GET /health/live` and `GET /health/ready` returning 200 OK against updated schema).
  - [x] Phase 3.7: Day 3 engineering documentation (`DAY_3_SCHEMA_IMPLEMENTATION.md`, `DAY_3_MIGRATION_REPORT.md`, `DAY_3_TEST_REPORT.md`).
- **Completion Criteria:** 15 business tables verified in PostgreSQL 16, 52/52 automated tests passing, live API health verified, zero cloud database leakage.

---

## Milestone 4: Deterministic Loan Policy & Preliminary Qualification Engine (Day 4 — Complete)
- **Goal:** Implement pure deterministic lending policy and qualification logic under the fundamental architectural rule "CODE DECIDES. LLM SPEAKS."
- **Phases:**
  - [x] Phase 4.1: Lending policy schemas, versioned identifiers (`POLICY_VERSION = "2026.11.14"`), and threshold constants.
  - [x] Phase 4.2: Personal Loan policy engine (FOIR formula, Available EMI capacity, salary FOIR boundary at ₹35,000, salary document checklist boundary at ₹20,000).
  - [x] Phase 4.3: MSME Business Loan policy engine (turnover threshold at ₹10 Lakh, calendar-aware registration vintage logic, ADB benchmark with lower-tier manual review flag, conditional FSSAI food licence).
  - [x] Phase 4.4: Residential Home Loan policy engine (80% indicative LTV arithmetic, property title checklist, income document bifurcation).
  - [x] Phase 4.5: Unified product dispatcher (`evaluate_loan_policy`) and persistence service (`persist_qualification_decision` mapping to PostgreSQL `qualification_decisions`, `document_checklists`, `document_checklist_items`, and `audit_events`).
  - [x] Phase 4.6: Automated unit test suite (25 tests covering all boundary conditions, decimal quantization, negative value rejection, zero float calculations).
  - [x] Phase 4.7: Real PostgreSQL integration test suite (4 tests verifying database persistence, checklist cascading, transaction rollbacks, and internal evaluation HTTP endpoint).
  - [x] Phase 4.8: Policy documentation (`DAY_4_POLICY_ENGINE.md`, `DAY_4_POLICY_TEST_REPORT.md`, `POLICY_VERSIONING.md`).
- **Completion Criteria:** 87/87 automated tests passing (70 unit + 17 integration), exact Decimal arithmetic, zero LLM dependency for financial decisions.

---

## Milestone 5: Audio Pipeline & Browser Voice Simulator (Day 5 — Complete)
- **Goal:** Build the browser-based audio simulator and FastAPI WebSocket streaming gateway for real-time microphone capture and validated PCM frame transport.
- **Phases:**
  - [x] Phase 5.1: WebSocket audio streaming gateway (`WS /ws/audio`) with versioned JSON handshake (`session_start`/`session_ready`/`session_stop`/`session_stopped`/`ack`/`error`), origin allowlisting, message size limits, and session duration timeout.
  - [x] Phase 5.2: Canonical binary frame protocol (`8`-byte big-endian header + `640`-byte PCM S16LE 16 kHz mono 20 ms payload = `648` bytes), strict sequence validation, bounded in-memory buffering, and minimal `voice_sessions`/`session_events` metadata persistence.
  - [x] Phase 5.3: React + TypeScript + Vite Voice Simulator (`frontend/`) with off-main-thread `AudioWorkletProcessor`, mono downmix, Blackman-windowed Sinc band-limited resampling to 16 kHz, bounded backpressure frame dropping with contiguous sequence preservation, and clean hardware teardown.
  - [x] Phase 5.4: Automated backend (`119/119` pytest) and frontend (`18/18` Vitest + `tsc -b && vite build`) verification, live browser microphone-to-gateway streaming test, and Day 5 protocol/test documentation.
- **Completion Criteria:** Real browser microphone audio captured, resampled to 16 kHz mono PCM S16LE, transmitted as validated 648-byte frames over `WS /ws/audio`, periodically acknowledged by FastAPI, and cleaned up with zero raw audio persistence (human English speech verified by user).

---

## Milestone 6: Voice Activity Detection (VAD) & Local STT Feasibility (Day 6 — Complete)
- **Goal:** Implement lightweight real-time WebRTC VAD segment boundary detection (`SILENCE -> SPEECH -> SILENCE`) and evaluate offline Kannada/English/Kanglish STT candidates safely without risking host resources.
- **Phases:**
  - [x] Phase 6.1: Evaluated VAD (`webrtcvad-wheels` vs `silero-vad`) and local STT candidates (`Shruti Kannada`, `Faster-Whisper`, `IndicConformer`) with Python 3.14 Windows wheel checks.
  - [x] Phase 6.2: Implemented `VoiceActivityDetector` (`src/nudisetu/audio/vad.py`) using `webrtcvad-wheels==2.0.14.post1`, validated `Settings` configuration, rolling onset smoothing, `300 ms` silence hangover, and bounded `100 ms` pre-roll buffer cleared on stop.
  - [x] Phase 6.3: Added `speech_started` / `speech_ended` WebSocket events and updated the React Voice Simulator UI (`frontend/`) to display VAD state, speech segments, total speech duration, aggressiveness mode, and explicit audio vs speech vs STT stage separation.
  - [x] Phase 6.4: Verified `140/140` backend pytest tests, `22/22` frontend Vitest tests, `tsc -b && vite build`, and isolated offline `shruti-kannada.cact` feasibility execution (`CACTUS_TELEMETRY=0`, `HF_HUB_OFFLINE=1`) on an offline English clip (`278.32 ms`, `93.89 MB` peak RSS).
- **Completion Criteria:** Real-time WebRTC VAD transitions verified in automated unit/integration tests and simulator UI, and local STT comparison + isolated offline feasibility benchmark documented.

---

## Milestone 7: Multilingual Local STT Benchmarking & Integration (Day 7 — Partial / In Review)
- **Goal:** Benchmark and prepare local multilingual speech recognition for Kannada, Indian English, and Kanglish.
- **Phases:**
  - [x] Phase 7.1: Curated manifest template + 15 human-verified `CC-BY-4.0` `sarvamai/indic-diarbench` clips (`5 kn`, `10 kn-en`; `en-IN` `0/10` pending authorized `Svarah`/consented speech).
  - [x] Phase 7.2: Implemented Unicode-aware normalization, WER/CER/RTF/script/code-switch harness (`src/nudisetu/stt/`) and benchmarked `Hima-ASR ONNX q4`, `Shruti Kannada`, and `Faster-Whisper small INT8` offline on CPU.
  - [x] Phase 7.3: Designed modular `STTProvider` / `AsyncSTTRunner` architecture (`stt_enabled=False` by default) with 24 unit tests + integrated/ran `scripts/data/fetch_indic_diarbench.py` (`89/89` rows, `kn=10` & `kn-en=10` across `17` unique recordings; `6` script unit tests; `129/129` unit tests, `33/33` Vitest, build clean).
  - [ ] Phase 7.4: Complete human listening review of `data/eval/day7_public/listening_review_checklist.csv`, re-benchmark reviewed clips, acquire authorized `Svarah` `en-IN` (`10`), obtain legal review for Gemma-derived weights, and wire approved STT provider into `WS /ws/audio`.
- **Completion Criteria:** Verified local transcription across Kannada, Indian English, and Kanglish human speech with measured WER, RAM/VRAM compliance, and license sign-off (pending `en-IN` samples & legal review; no completion tag yet).

---

## Milestone 5: Deterministic Policy Engine & Dialogue State Machine
- **Goal:** Implement the "CODE DECIDES" core loan questionnaire and screening engine.
- **Phases:**
  - Phase 5.1: Conversation state machine (welcome, loan_type, details_gathering, validation, screening, checklist, handover).
  - Phase 5.2: Deterministic calculation modules (FOIR, LTV, Available EMI, Sales vintage checks).
  - Phase 5.3: Financial entity extraction parser with number/currency normalization (Lakhs, Crores, Thousands).
- **Completion Criteria:** Unit test suite verifying 100% deterministic decision consistency across 50+ test loan scenarios.

---

## Milestone 6: Local LLM Dialogue Management & Output Response Guard
- **Goal:** Natural language interaction powered by quantized local LLM under strict guardrails.
- **Phases:**
  - Phase 6.1: Local LLM runtime integration (llama.cpp / Ollama with 4-bit quantised model).
  - Phase 6.2: Structured prompt templates enforcing persona, language switching, and one-question-at-a-time rules.
  - Phase 6.3: Output Response Guard validating generated utterances against deterministic business rules before synthesis.
- **Completion Criteria:** Zero policy hallucination across adversarial test prompts; fallback triggers functioning reliably.

---

## Milestone 7: Text-to-Speech (TTS) & Real-time Audio Delivery
- **Goal:** Low-latency Kannada and English speech synthesis with natural inflection.
- **Phases:**
  - Phase 7.1: Local TTS engine evaluation and deployment (Piper / FastSpeech2 ONNX).
  - Phase 7.2: Audio chunking and streaming delivery via WebSocket to browser simulator.
  - Phase 7.3: Barge-in interruption cancellation handler.
- **Completion Criteria:** First-audio-packet latency <200 ms post-LLM generation.

---

## Milestone 8: Local Persistence & Document Checklist Integration
- **Goal:** Secure self-hosted data storage and lead distribution.
- **Phases:**
  - Phase 8.1: PostgreSQL schema migration (Leads, Sessions, Minimal structured audit events).
  - Phase 8.2: Synthetic data generator for load and stress testing.
  - Phase 8.3: WhatsApp / SMS checklist payload dispatch service.
- **Completion Criteria:** Lead records stored with full audit trail, zero unconsented verbatim voice/transcripts stored.

---

## Milestone 9: Operations Dashboard & Monitoring
- **Goal:** Real-time visibility into lead qualification and agent metrics.
- **Phases:**
  - Phase 9.1: React/Vite dashboard for loan officers to review pending leads and screening outcomes.
  - Phase 9.2: Human handover console with live call transfer status.
  - Phase 9.3: System telemetry and latency monitoring (p50, p90, p99 metrics).
- **Completion Criteria:** Operations dashboard displaying live sessions and screening statistics.
