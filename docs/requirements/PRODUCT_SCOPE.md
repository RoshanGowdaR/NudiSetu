# Product Scope & System Boundaries: NudiSetu

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-23  
**Status:** Approved Engineering Baseline  

---

## 1. System Vision & Purpose

**NudiSetu** is an intelligent, self-hosted, multilingual AI voice-agent platform designed to automate the initial customer interaction and lead qualification process for financial services organizations in Karnataka and broader Indian markets.

The platform bridges the gap between regional spoken languages and automated core lending workflows, providing human-like conversational voice qualification while enforcing strict, deterministic financial policies.

---

## 2. Target Products & Scope of Qualification

NudiSetu supports preliminary screening and document checklist preparation for three primary retail lending categories:

```
                            ┌────────────────────────────────────────┐
                            │               NudiSetu                 │
                            │      Multilingual Voice Agent          │
                            └───────────────────┬────────────────────┘
                                                │
         ┌──────────────────────────────┼──────────────────────────────┐
         ▼                              ▼                              ▼
┌──────────────────┐           ┌──────────────────┐           ┌──────────────────┐
│  Personal Loans  │           │  Business Loans  │           │   Home Loans /   │
│  (Salaried Lead) │           │  (SME / Trader)  │           │     Mortgage     │
└──────────────────┘           └──────────────────┘           └──────────────────┘
```

### 2.1 Personal Loans (Salaried Applicants)
- **Target Profile:** Salaried employees in private corporations, government institutions, and established commercial enterprises.
- **Qualification Scope:** Net monthly salary collection, existing monthly debt obligations (EMIs), calculation of Fixed Obligation to Income Ratio (FOIR), calculation of maximum available EMI, indicative tenure determination, and salary-band document checklist dispatch.

### 2.2 Business Loans (Self-Employed / MSMEs)
- **Target Profile:** Proprietors, traders, partnerships, and small-to-medium enterprise owners.
- **Qualification Scope:** Monthly sales turnover assessment, business registration vintage verification, Average Daily Bank Balance (ADB) screening, indicative loan range calculation, and enterprise compliance checklist generation.

### 2.3 Home Loans / Mortgage (Purchase & Construction)
- **Target Profile:** Individuals seeking financing for residential property acquisition or self-construction.
- **Qualification Scope:** Property valuation assessment, indicative Loan-to-Value (LTV) calculation, property title and Khata documentation verification, and segmented employment documentation dispatch.

---

## 3. Supported Languages & Spoken Dialects

1. **Kannada (ಕನ್ನಡ):** Native spoken dialogue including common conversational idioms, dialectal variations, and colloquial numerical expressions (e.g., ಲಕ್ಷ, ಸಾವಿರ, ತಿಂಗಳಿಗೆ).
2. **Indian English:** Professional and colloquial Indian English pronunciation and syntax.
3. **Kanglish (Code-Switching):** Natural alternating usage of Kannada and English within the same sentence or conversation turn (e.g., *"Nange 20 lakhs personal loan beku, my monthly salary is 50,000"*).

---

## 4. In-Scope vs Out-of-Scope Capabilities

### 4.1 In-Scope Capabilities
- **Streaming Voice Dialogue:** Bidirectional real-time voice streaming with turn-taking and conversational barge-in support.
- **Deterministic Qualification:** Rigid algorithmic execution of lending policies, FOIR/LTV calculations, and screening rules without LLM intervention.
- **Contextual Corrections:** Real-time correction tracking (e.g., *"Make that 25 lakhs, not 20"*).
- **Single-Turn Cadence:** Sequential, one-question-at-a-time dialogue to ensure telephone clarity.
- **Number Confirmation:** Explicit spoken confirmation of critical financial parameters before state progression.
- **AI Identity & Recording Notice:** Upfront disclosure of automated AI identity and call recording consent.
- **Document Checklist Preparation:** Automated generation of customized document checklists based on collected lead attributes.
- **Human Handover & Callback Scheduling:** Real-time transfer to human queue or structured scheduling of callback appointments.
- **Self-Hosted Privacy:** Zero external network transmission of voice data or customer PII.

### 4.2 Out-of-Scope Capabilities (Day 1 / Initial Release)
- **Final Underwriting & Credit Approval:** The platform performs preliminary screening only; it does not issue binding loan sanction letters or credit approvals.
- **Live Credit Bureau Pulls:** Direct automated Experian/CIBIL API queries are out of scope for initial voice sessions (customer-reported scores used initially).
- **Voice Collection of Sensitive PII:** Collecting Aadhaar numbers, PAN numbers, bank account numbers, OTPs, or passwords over voice is strictly prohibited.
- **Core Banking Disbursal:** Direct integration with core banking payment rails for automated loan disbursement is out of scope.
- **Direct Outbound PSTN Dialing:** Day 1 focuses on the local Web Audio Simulator and audio gateway; PSTN/SIP trunk integration is scheduled for Milestone 9.
