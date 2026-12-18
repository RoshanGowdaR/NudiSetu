# NudiSetu Day 3: Core Business Database & Customer Management Foundation

**Date:** 2026-11-23  
**Status:** Completed & Accepted  
**Author:** Lead Backend Architect & Senior Software Engineer  
**Component:** `nudisetu.storage` (SQLAlchemy 2.0 Async ORM) & `nudisetu.schemas` (Pydantic v2)  
**Database:** PostgreSQL 16 (`nudisetu_postgres` on `127.0.0.1:5432`)  
**Target Alembic Revision:** `d9635985dfe7` (chained from baseline `3b93178776a8`)  

---

## 1. Executive Summary

Day 3 establishes the primary business data persistence foundation for **NudiSetu (ನುಡಿಸೇತು)**. Built strictly on local, self-hosted PostgreSQL 16 using SQLAlchemy 2.0 declarative models and Pydantic v2 schemas, this layer operationalizes all customer management, loan qualification, document checklist, voice session metadata, and compliance audit tracking.

### Core Architectural Guarantees Enforced:
1. **Single Source of Truth:** Local PostgreSQL 16 container (`nudisetu_postgres`) with persistent Docker volume `nudisetu_postgres_data`. Zero cloud dependencies (no hosted Supabase, no Firebase).
2. **Zero Sensitive PII & Audio Storage:** Strictly zero storage of raw Aadhaar numbers, PAN numbers, raw audio streams, or verbatim transcripts. Phone numbers are stored exclusively as 64-character SHA-256 hashes (`phone_hash`) alongside masked display strings (`phone_masked`).
3. **Exact Financial Decimal Arithmetic:** All monetary fields utilize PostgreSQL `NUMERIC(12, 2)` mapped directly to Python `decimal.Decimal`. Zero floating-point types (`float` or `REAL`) are permitted in financial calculations or storage.
4. **Normalized Customer & Lead Architecture:** Resolves the architectural separation between individual prospective borrowers (`customers`) and discrete loan inquiry attempts (`leads`), supporting multi-loan journeys for recurring applicants while maintaining full query compatibility with Day 1 data specifications.
5. **Deterministic Constraint Enforcement:** Every entity is bounded by database-level CHECK constraints, foreign keys with explicit delete cascades, and unique indexes to guarantee integrity regardless of application layer anomalies.

---

## 2. Implemented Schema Architecture (15 Business Tables)

The schema establishes 15 relational tables grouped logically across 7 business domains:

```mermaid
erDiagram
    CUSTOMERS ||--o{ CUSTOMER_CONSENTS : grants
    CUSTOMERS ||--o{ LEADS : initiates
    CUSTOMERS ||--o{ LOAN_APPLICATIONS : submits
    CUSTOMERS ||--o{ VOICE_SESSIONS : participates
    CUSTOMERS ||--o{ CALLBACK_REQUESTS : requests
    CUSTOMERS ||--o{ HUMAN_HANDOVERS : transferred

    LEADS ||--o{ LOAN_APPLICATIONS : originates
    LEADS ||--o{ VOICE_SESSIONS : references

    LOAN_APPLICATIONS ||--o| PERSONAL_LOAN_DETAILS : has_product_spec
    LOAN_APPLICATIONS ||--o| BUSINESS_LOAN_DETAILS : has_product_spec
    LOAN_APPLICATIONS ||--o| HOME_LOAN_DETAILS : has_product_spec
    LOAN_APPLICATIONS ||--o{ QUALIFICATION_DECISIONS : evaluated_by
    LOAN_APPLICATIONS ||--o{ DOCUMENT_CHECKLISTS : requires

    DOCUMENT_CHECKLISTS ||--o{ DOCUMENT_CHECKLIST_ITEMS : contains
    VOICE_SESSIONS ||--o{ SESSION_EVENTS : emits
```

### Table Inventory & Structural Specification

| # | Table Name | Primary Key | Foreign Keys | Key Constraints & Indexes |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `customers` | `id` (UUID) | None | `UNIQUE(phone_hash)`, `CK(preferred_language)`, `CK(status)` |
| 2 | `customer_consents` | `id` (UUID) | `customer_id` -> `customers.id` (CASCADE), `session_id` -> `voice_sessions.id` (SET NULL) | `CK(consent_type)`, `CK(captured_channel)`, `idx_consents_customer_id` |
| 3 | `leads` | `id` (UUID) | `customer_id` -> `customers.id` (CASCADE) | `CK(loan_type)`, `CK(lead_source)`, `CK(lead_status)`, `CK(current_screening_status)` |
| 4 | `loan_applications` | `id` (UUID) | `customer_id` -> `customers.id` (CASCADE), `lead_id` -> `leads.id` (SET NULL) | `CK(requested_amount > 0)`, `CK(tenure_months > 0)`, `CK(loan_type)`, `CK(application_status)` |
| 5 | `personal_loan_details` | `id` (UUID) | `application_id` -> `loan_applications.id` (CASCADE, UNIQUE) | `CK(monthly_net_income >= 0)`, `CK(existing_monthly_emis >= 0)` |
| 6 | `business_loan_details` | `id` (UUID) | `application_id` -> `loan_applications.id` (CASCADE, UNIQUE) | `CK(monthly_turnover >= 0)`, `CK(average_daily_balance >= 0)` |
| 7 | `home_loan_details` | `id` (UUID) | `application_id` -> `loan_applications.id` (CASCADE, UNIQUE) | `CK(estimated_property_value > 0)`, `CK(monthly_income >= 0)` |
| 8 | `voice_sessions` | `id` (UUID) | `customer_id` -> `customers.id` (SET NULL), `lead_id` -> `leads.id` (SET NULL) | `UNIQUE(session_token)`, `CK(initial_language)`, `CK(terminal_state)` |
| 9 | `session_events` | `id` (UUID) | `session_id` -> `voice_sessions.id` (CASCADE) | `CK(turn_index >= 0)`, `idx_session_events_session_turn` |
| 10 | `qualification_decisions` | `id` (UUID) | `application_id` -> `loan_applications.id` (CASCADE), `lead_id` -> `leads.id`, `session_id` -> `voice_sessions.id` | `CK(screening_status IN 5 valid states)`, `CK(loan_type)` |
| 11 | `document_checklists` | `id` (UUID) | `application_id` -> `loan_applications.id` (CASCADE), `lead_id` -> `leads.id` | `CK(loan_type)`, `CK(dispatch_channel)`, `CK(dispatch_status)` |
| 12 | `document_checklist_items` | `id` (UUID) | `checklist_id` -> `document_checklists.id` (CASCADE) | `CK(submission_status)`, `CK(verification_status)` |
| 13 | `callback_requests` | `id` (UUID) | `customer_id` -> `customers.id` (CASCADE), `lead_id` -> `leads.id`, `session_id` -> `voice_sessions.id` | `CK(customer_preferred_language)`, `CK(status)` |
| 14 | `human_handovers` | `id` (UUID) | `customer_id` -> `customers.id` (CASCADE), `lead_id` -> `leads.id`, `session_id` -> `voice_sessions.id` | `CK(handover_status)` |
| 15 | `audit_events` | `id` (UUID) | None (Polymorphic `entity_type` + `entity_id`) | `CK(actor_type)`, `idx_audit_events_entity`, `idx_audit_events_action`, `idx_audit_events_created_at` |

---

## 3. Product-Specific Loan Details Architecture

To avoid a sparse, denormalized single application table, NudiSetu uses a clean 1-to-1 extension pattern for each lending product type:

1. **Salaried Personal Loans (`personal_loan_details`):**
   - Captures `employment_type` (`salaried_private`, `salaried_govt`, `salaried_mnc`), `monthly_net_income`, `existing_monthly_emis`, `employer_name`, `salary_payment_mode` (`bank_transfer`, `cash`, `cheque`), and `employment_vintage_months`.
2. **MSME Business Loans (`business_loan_details`):**
   - Captures `business_name`, `business_type` (`retail_trader`, `wholesale_trader`, `manufacturing`, `services`, `kirana_store`), `registration_type` (`gst`, `udyam`, `shop_establishment`, `trade_licence`, `unregistered`), `registration_vintage_months`, `monthly_turnover`, `average_daily_balance`, and `has_fssai_licence`.
3. **Residential Home Loans (`home_loan_details`):**
   - Captures `property_type` (`ready_apartment`, `under_construction_apartment`, `independent_house`, `plot_and_construction`, `renovation`), `property_purpose` (`self_occupancy`, `investment`), `estimated_property_value`, `applicant_income_type` (`salaried`, `self_employed`), `monthly_income`, `existing_monthly_emis`, and `khata_type` (`e_khata`, `a_khata`, `b_khata`).

---

## 4. Privacy & Consent Architecture

In strict adherence to the **Digital Personal Data Protection Act (DPDPA)** and NudiSetu's architectural guidelines:
- **Zero Raw PII:** Neither Aadhaar numbers nor PAN numbers are accepted, processed, or persisted.
- **Irreversible Phone Indexing:** Customers are recognized across interactions through `phone_hash` (`SHA-256` hexadecimal string, 64 characters). Display interfaces exclusively receive `phone_masked` (`XXXXXX1234`).
- **Granular Consent Categorization:** `customer_consents` tracks individual affirmative consents across:
  - `call_interaction`
  - `voice_recording`
  - `transcript_retention`
  - `third_party_handover`
  - `data_processing`
  Each consent captures timestamp, granting status, revocation timestamp (for right-to-forget compliance), and capturing channel (`voice_prompt`, `browser_simulator`, `sms_opt_in`, `written_consent`).
- **Zero Raw Audio / Verbatim Transcripts:** Voice sessions emit only structured event logs (`session_events`) recording state transitions and validated business parameters, completely omitting acoustic recordings or full conversational transcripts.

---

## 5. Pydantic v2 Separation & Type Safety

The domain is cleanly bifurcated between storage representations and schema contracts:
- `src/nudisetu/storage/models/`: SQLAlchemy 2.0 ORM models using `Mapped[...]` and `mapped_column(...)`.
- `src/nudisetu/schemas/`: Pydantic v2 models leveraging `ConfigDict(from_attributes=True)`.
  - **Create schemas** enforce mandatory parameters, length boundaries, and strict positive numerical bounds (`gt=0`, `ge=0`).
  - **Response schemas** guarantee safe data serialization, masking, and exclusion of internal keys.
  - **Domain Enums** (`nudisetu.schemas.enums`) unify language, status codes, and channels across both storage CHECK constraints and API validators.
