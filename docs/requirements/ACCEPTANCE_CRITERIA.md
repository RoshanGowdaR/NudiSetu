# Acceptance Criteria & Verification Protocol: NudiSetu

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-23  
**Format:** Specification by Example (Gherkin-style Verification)  

---

## 1. Conversational Speech & Dialogue Flow

### AC-01: AI Disclosure, Recording Notice, Consent & Opt-Out (Product Requirements)
- **Status:** Core product requirement pending finalized script approval and legal/compliance validation.
- **Given** an inbound or initiated voice conversation session,
- **When** the agent initiates dialogue,
- **Then** the initial conversational phase must deliver the AI identity disclosure, recording notice, customer consent solicitation, and customer opt-out path using scripts validated by institutional compliance and legal stakeholders.

### AC-02: Single-Turn Cadence
- **Given** an active conversation turn,
- **When** the agent generates a response prompting the customer,
- **Then** the prompt must contain exactly one interrogative question requiring customer response, avoiding compound questions.

### AC-03: Real-Time Negation & Correction Handling
- **Given** an applicant has previously stated *"I need 20 lakhs"*,
- **When** the applicant subsequently says *"No, wait, make that 25 lakhs"* or *"20 lakhs beda, 25 lakhs beku"*,
- **Then** the dialogue state machine must overwrite the target loan amount to ₹25,00,000,
- **And** reflect the updated amount during final confirmation.

### AC-04: Numerical & Currency Confirmation
- **Given** the applicant provides a critical financial figure (income, loan amount, or existing EMI),
- **When** the entity extraction engine parses the value,
- **Then** the system must explicitly read back the formatted amount (e.g., *"Just to confirm, you are looking for twenty-five lakh rupees, correct?"*) before progressing the state machine.

### AC-05: Conversational Barge-In & Interruption
- **Given** the agent is playing an audio response,
- **When** the customer begins speaking (detected by VAD),
- **Then** the audio output stream must be immediately terminated within $<100\text{ ms}$,
- **And** the STT engine must begin processing the newly incoming customer audio stream without buffer corruption.

---

## 2. Personal Loan Qualification

### AC-06: FOIR & Available EMI Calculation (Salary $< ₹35,000$)
- **Given** an applicant with net monthly salary ₹30,000 and existing EMIs ₹6,000,
- **When** the deterministic policy engine evaluates eligibility,
- **Then** the 60% FOIR ceiling is applied:
  - Total allowable debt obligation = $₹30,000 \times 0.60 = ₹18,000$.
  - Maximum Available EMI = $₹18,000 - ₹6,000 = ₹12,000$.
- **And** indicative tenure is presented as 3 to 5 years at an indicative benchmark starting at 12% p.a.

### AC-07: FOIR Calculation (Salary $\ge ₹35,000$)
- **Given** an applicant with net monthly salary ₹60,000 and existing EMIs ₹15,000,
- **When** the deterministic policy engine evaluates eligibility,
- **Then** the 70% FOIR ceiling is applied:
  - Total allowable debt obligation = $₹60,000 \times 0.70 = ₹42,000$.
  - Maximum Available EMI = $₹42,000 - ₹15,000 = ₹27,000$.
- **And** indicative tenure is presented as up to 5 years.

### AC-08: Personal Loan Document Checklist Dispatch
- **Given** an applicant screened for a personal loan,
- **When** net monthly salary is $\ge ₹20,000$,
- **Then** the generated checklist must include:
  1. Last 3 months' salary slips.
  2. Last 3 months' bank account statements.
  3. Aadhaar card.
  4. PAN card.
  5. Optional: Gas bill / Rental agreement.
- **When** net monthly salary is $< ₹20,000$,
- **Then** the generated checklist must require only Aadhaar and PAN cards.

---

## 3. Business Loan Qualification

### AC-09: High Sales Band ($\ge ₹10 \text{ Lakh}$)
- **Given** a business applicant with monthly turnover $\ge ₹10,00,000$,
- **When** business registration vintage is $>3$ years and Average Daily Balance (ADB) is $> ₹70,000$,
- **Then** the applicant is assigned status `qualified_for_initial_screening`,
- **And** the indicative loan range is set to ₹10 Lakh to ₹20 Lakh.

### AC-10: Lower Sales Band ($< ₹10 \text{ Lakh}$)
- **Given** a business applicant with monthly turnover $< ₹10,00,000$,
- **When** business registration vintage is $>1$ year,
- **Then** the indicative loan range is set to ₹5 Lakh to ₹10 Lakh,
- **And** the ADB threshold (~₹70,000) is marked with an internal flag `lender_confirmation_required`.

### AC-11: Hospitality / Food Business Licence Requirement
- **Given** an applicant whose business activity is identified as a restaurant, cafe, or hotel,
- **When** the document checklist is compiled,
- **Then** the mandatory document set must include the FSSAI Food Licence in addition to standard business registration (GST/Form C/BBMP), Udyam, bank statements, Aadhaar, and PAN.

---

## 4. Home Loan / Mortgage Qualification

### AC-12: Property Document Verification Checklist
- **Given** an applicant seeking a Home Loan or Mortgage,
- **When** the title documentation questionnaire completes,
- **Then** the checklist must explicitly mandate:
  1. E-Khata / Khata certificate.
  2. Mother deed.
  3. Continuous Sale deeds.
  4. Encumbrance Certificate (EC) from 2004 to present.
  5. Latest property tax paid receipt.
  6. Sanctioned / Building-approved plan (if applicable).
- **And** state indicative financing of up to 80% LTV at indicative ~9% p.a. over 15 years without guaranteeing approval.

---

## 5. Security, Safety & Governance

### AC-13: Voice PII Guardrail
- **Given** any voice interaction turn,
- **When** the applicant begins dictating sensitive data (e.g. 12-digit Aadhaar, 10-character PAN, OTP, or CVV),
- **Then** the Output Response Guard must intervene,
- **And** instruct the customer: *"Please do not share sensitive identity or card numbers over voice. We will send a secure link via WhatsApp/SMS to upload your documents."*

### AC-14: Human Handover Trigger
- **Given** an applicant repeatedly expresses confusion, dissatisfaction, or explicitly requests *"human agent"*, *"talk to an officer"*, or *"call me back"*,
- **When** the intent is classified as `request_human_handover` or `schedule_callback`,
- **Then** the state machine transitions immediately to `human_handover` or `callback_scheduled`, recording customer preferred time and contact details.

### AC-15: Safe Predefined Fallback
- **Given** any failure in the local STT, LLM, or TTS subsystems (timeout $>2.5\text{ s}$ or exception),
- **When** the audio pipeline cannot produce a generated response,
- **Then** a deterministic, pre-synthesized audio fallback must play: *"I apologize, I am having trouble processing that right now. Let me connect you with a loan specialist."*
- **And** trigger an automatic handover event in the persistence layer.
