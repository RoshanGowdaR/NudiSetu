# Requirements Specification (PRD): NudiSetu

**Baseline Date:** 2026-11-23  
**Status:** Active Baseline  

---

## 1. Functional Requirements (FR)

### 1.1 Speech & Language Interface
- **FR-01 (Multilingual Understanding):** Support continuous voice dialogue in Kannada (ಕನ್ನಡ), Indian English, and Kanglish (code-switched Kannada-English).
- **FR-02 (Conversational Turn-Taking & Barge-in):** Support Voice Activity Detection (VAD) with client-side or streaming server-side barge-in interruption detection to allow users to interrupt the AI naturally.
- **FR-03 (Conversational Repair & Negation Handling):** Dynamically track user corrections (e.g., *"I need 20 lakhs... no, make that 25 lakhs"*, *"Wait, not 40k, my in-hand is 45k"*) and update state deterministically.
- **FR-04 (Single-Prompt Questioning):** Enforce one question per turn to prevent cognitive overload over voice channels.
- **FR-05 (Confirmation Protocol):** Explicitly confirm critical financial numbers (loan amount, monthly income, existing EMIs) before triggering eligibility checks.

### 1.2 Deterministic Policy & Qualification Engine
- **FR-06 (Personal Loan Screening):**
  - Calculate FOIR: $\text{FOIR} = \frac{\text{existing EMIs} + \text{proposed EMI}}{\text{net monthly salary}} \times 100$.
  - Enforce ceiling: Net salary < ₹35,000 $\rightarrow$ 60% FOIR max; Net salary $\ge$ ₹35,000 $\rightarrow$ 70% FOIR max.
  - Compute Available EMI: $(\text{net salary} \times \text{FOIR ceiling}) - \text{existing EMIs}$.
  - Indicative tenure: 3–5 years (lower salary) vs 5 years (higher salary).
  - Indicative interest rate reference: 12% p.a. (never guaranteed).
- **FR-07 (Business Loan Screening):**
  - Monthly Sales $\ge$ ₹10 Lakh: Registration age > 3 years, Average Daily Balance (ADB) > ₹70,000, indicative loan range ₹10–20 Lakh.
  - Monthly Sales < ₹10 Lakh: Registration age > 1 year, ADB $\approx$ ₹70,000 (marked as requiring lender confirmation), indicative loan range ₹5–10 Lakh.
- **FR-08 (Home Loan / Mortgage Guidance):**
  - Indicative 80% LTV for purchase/construction.
  - Indicative 9% p.a. annual interest reference, indicative 15-year tenure.
  - Required property checklist: E-Khata / Khata certificate, Mother deed, Sale deeds, Encumbrance Certificate (EC) from 2004 to present, latest property tax receipt, building approval plan.
- **FR-09 (Preliminary Screening States):**
  - System must classify applicant into internal screening states:
    - `qualified_for_initial_screening`
    - `not_qualified_for_initial_screening`
    - `needs_more_information`
    - `manual_review`
    - `unsupported_product_or_lender`
  - Internal states must never be presented as final bank credit decisions.

### 1.3 Handover, Checklist & Operations
- **FR-10 (Human Handover & Callbacks):** Allow applicant to request a human loan officer or schedule a callback at a specific date/time.
- **FR-11 (WhatsApp / SMS Checklist Dispatch):** Prepare a deterministic document checklist payload mapped to the applicant's salary/business profile for out-of-band transmission.
- **FR-12 (AI Disclosure & Recording Notice):** Announce AI identity and recording notice within the initial 5 seconds of the call.

---

## 2. Non-Functional Requirements (NFR)

- **NFR-01 (Turn Latency Target):** Target end-to-end voice latency of 500–600 ms at p90 (measured from user speech cessation to first audio packet generated).
- **NFR-02 (Compute Concurrency):** Maintain stable execution on an NVIDIA RTX 3050 (6 GB VRAM) with maximum VRAM budget $\le 5.2$ GB.
- **NFR-03 (Local Privacy Boundary):** Zero external API calls for audio transcription or customer PII.
- **NFR-04 (Fallback & Resilience):** In case of STT/LLM failure, fallback to a deterministic canned response prompting repetition or human agent routing.

---

## 3. Unresolved Business Questions & Assumptions (Flagged for Review)

1. **Credit Score Thresholds:** Exact minimum CIBIL score cutoff across personal and business loans is not defined.
2. **Loan Cap Envelopes:** Universal minimum and maximum loan limits per lender are pending.
3. **Lender Specific Pricing:** Specific lender partnership rates and processing fee schedules are unconfirmed.
4. **Hard-Stop Policy Definitions:** Specific hard-stop rules for cash salaries, non-registered businesses, and B-Khata properties require confirmation.
5. **Document Weighting:** The mathematical usage and credit implication of document importance percentages remain pending specification.
