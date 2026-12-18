# Project Specification: NudiSetu

## 1. Vision & Identity

**NudiSetu** (ನುಡಿಸೇತು — Bridge between Languages and Conversations) is a production-grade, self-hosted multilingual AI voice-agent platform designed to automate initial loan lead qualification and customer conversational interactions for financial services enterprises.

### Core Mission
Provide natural, high-accuracy, low-latency conversational voice assistance in Kannada, English, and Kanglish (Kannada-English code-switching) to engage loan applicants, collect structured financial information, screen leads deterministically against lender policies, generate document checklists, and coordinate seamless handovers to human loan officers.

---

## 2. Core Architectural Principle: "CODE DECIDES. LLM SPEAKS."

The foundational engineering axiom governing NudiSetu is:

> **CODE DECIDES. LLM SPEAKS.**

- **Deterministic Code Ownership:** Application logic exclusively controls conversation state machines, questionnaire progression, field validation, FOIR and LTV calculations, preliminary screening decisions, callback scheduling, and CRM persistence.
- **LLM Function:** The language model functions strictly as an interactive speech-language interface: extracting structured entities from conversational vernacular, interpreting colloquial Kannada/Kanglish expressions, formulating polite, context-aware responses based on approved prompts, and repairing transcription ambiguities using dialogue context.
- **Strict Guardrails:** The LLM is never permitted to calculate eligibility independently, override business policies, or promise loan approval. All output text is verified by an output response guard before speech synthesis.

---

## 3. Product Scope & Supported Products

1. **Personal Loans:** Salaried applicants; FOIR-based debt-to-income screening; salary slab document checklists.
2. **Business Loans:** Self-employed traders and enterprise owners; vintage registration validation; average bank balance verification; turnover-based credit assessment.
3. **Home Loans / Mortgage:** Purchase and construction loans; indicative LTV and property title document checklists (Khata, Mother Deed, EC 2004–present).

---

## 4. Hardware Constraints & Deployment Topology

- **Host Workstation:** Windows 11, NVIDIA GeForce RTX 3050 Laptop GPU (6 GB VRAM), 16 GB System RAM, 115 GB Free Disk.
- **Inference Budget:** Total simultaneous VRAM footprint must not exceed 5.5 GB to prevent memory thrashing.
  - Speech Recognition (STT): Faster-Whisper / CTC (~1.0 GB VRAM)
  - Language Model (LLM): 3B–7B parameter model in 4-bit quantisation (GGUF / AWQ) (~3.0 GB VRAM)
  - Speech Synthesis (TTS): ONNX / Piper TTS (~0.8 GB VRAM)
- **Local-First Mandate:** Core processing occurs on-premises without dependency on third-party cloud audio or LLM APIs, ensuring zero egress of raw customer audio or PII.

---

## 5. Security, Privacy & Regulatory Compliance Position

- **Local-First Architecture:** NudiSetu employs a local-first data architecture. Applicable legal, regulatory, financial-institution, and privacy requirements must be validated by authorized compliance and legal stakeholders.
- **Zero Sensitive Credential Collection:** Under no circumstances are OTPs, CVVs, passwords, or payment credentials solicited or processed.
- **Voice PII Minimization:** Government identifiers (Aadhaar, PAN) are not collected via voice dialogue; applicants receive secure digital checklist links (e.g. WhatsApp / SMS) for out-of-band document submission.
- **PII Masking:** Any customer identifiers are pseudonymised or masked before processing through local language models.
- **Disclosures & Consent:** Automated recording disclosures, AI agent identity announcements, customer consent, and opt-out options are established as mandatory product requirements pending approved scripts and legal validation.
- **Synthetic Development Baseline:** Only synthetic customer profiles and mock transcripts are committed to version control.
