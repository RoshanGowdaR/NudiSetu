# Relational Data Model Specification: NudiSetu

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-23  
**Status:** Approved Architectural Baseline  

---

## 1. Entity-Relationship Overview

The NudiSetu relational schema is organized around the lifecycle of a loan applicant lead and their conversational qualification sessions:

```mermaid
erDiagram
    LEADS ||--o{ VOICE_SESSIONS : "conducts"
    LEADS ||--o{ QUALIFICATION_DECISIONS : "evaluates"
    LEADS ||--o{ DOCUMENT_CHECKLISTS : "generates"
    LEADS ||--o{ CALLBACK_REQUESTS : "schedules"
    VOICE_SESSIONS ||--o{ TRANSCRIPTS : "contains"
    VOICE_SESSIONS ||--o{ SESSION_TELEMETRY : "records"

    LEADS {
        uuid id PK
        varchar phone_hash "SHA-256 Pseudonym"
        varchar applicant_name_masked
        varchar loan_type "personal | business | home"
        varchar current_screening_status
        timestamp created_at
        timestamp updated_at
    }

    VOICE_SESSIONS {
        uuid id PK
        uuid lead_id FK
        varchar session_token UK
        varchar channel "browser_simulator | telephony_sip"
        varchar initial_language "kannada | english | kanglish"
        boolean recording_consent_granted "Explicit consent recorded"
        boolean transcript_retention_consent "Explicit text log consent"
        varchar terminal_state
        integer total_turns
        integer total_duration_seconds
        timestamp started_at
        timestamp ended_at
    }

    SESSION_EVENTS {
        uuid id PK
        uuid session_id FK
        integer turn_index
        varchar event_type "state_transition | entity_confirmed"
        jsonb structured_payload "Extracted parameters & decision state"
        boolean pii_redaction_verified
        timestamp created_at
    }

    QUALIFICATION_DECISIONS {
        uuid id PK
        uuid lead_id FK
        uuid session_id FK
        varchar loan_type
        numeric declared_income
        numeric declared_existing_emis
        numeric requested_loan_amount
        numeric calculated_foir_percentage
        numeric available_emi_capacity
        numeric indicative_ltv_percentage
        varchar screening_status
        jsonb policy_rules_applied
        timestamp evaluated_at
    }

    DOCUMENT_CHECKLISTS {
        uuid id PK
        uuid lead_id FK
        varchar loan_type
        jsonb mandatory_documents
        jsonb optional_documents
        varchar dispatch_channel "whatsapp | sms | none"
        varchar dispatch_status "pending | sent | failed"
        timestamp generated_at
    }

    CALLBACK_REQUESTS {
        uuid id PK
        uuid lead_id FK
        uuid session_id FK
        timestamp requested_callback_time
        varchar contact_number_masked
        varchar customer_preferred_language
        varchar handover_reason
        varchar status "pending | in_progress | resolved"
        timestamp created_at
    }
```

---

## 2. Table Specifications & Schema Definitions

### 2.1 `leads` Table
Primary entity representing a prospective borrower.

```sql
CREATE TABLE leads (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    phone_hash VARCHAR(64) NOT NULL, -- SHA-256 hash of telephone number for deduplication
    phone_masked VARCHAR(20) NOT NULL, -- Masked phone number (e.g. +91-XXXXX-98765)
    applicant_name VARCHAR(100),
    loan_type VARCHAR(30) NOT NULL CHECK (loan_type IN ('personal', 'business', 'home', 'unspecified')),
    current_screening_status VARCHAR(50) NOT NULL DEFAULT 'needs_more_information',
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_leads_phone_hash ON leads (phone_hash);
CREATE INDEX idx_leads_screening_status ON leads (current_screening_status);
CREATE INDEX idx_leads_created_at ON leads (created_at DESC);
```

### 2.2 `voice_sessions` Table
Tracks discrete voice qualification calls or browser simulator runs, including explicit customer consent state.

```sql
CREATE TABLE voice_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lead_id UUID REFERENCES leads(id) ON DELETE SET NULL,
    session_token VARCHAR(64) NOT NULL UNIQUE,
    channel VARCHAR(30) NOT NULL DEFAULT 'browser_simulator' CHECK (channel IN ('browser_simulator', 'telephony_sip', 'pstn')),
    initial_language VARCHAR(20) NOT NULL DEFAULT 'kannada',
    recording_consent_granted BOOLEAN NOT NULL DEFAULT FALSE, -- Must be explicitly captured
    transcript_retention_consent BOOLEAN NOT NULL DEFAULT FALSE, -- Must be explicitly captured
    terminal_state VARCHAR(50) NOT NULL,
    total_turns INTEGER NOT NULL DEFAULT 0,
    total_duration_seconds INTEGER NOT NULL DEFAULT 0,
    started_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    ended_at TIMESTAMPTZ
);

CREATE INDEX idx_voice_sessions_lead_id ON voice_sessions (lead_id);
CREATE INDEX idx_voice_sessions_started_at ON voice_sessions (started_at DESC);
```

### 2.3 Transcript Storage Strategy: Consent-Aware Minimal Structured Records

> **MANDATORY POLICY ON TRANSCRIPT STORAGE:**  
> 1. **No Verbatim Transcripts by Default:** To minimize data exposure and regulatory risk, full verbatim conversation text is **not persisted by default**.
> 2. **Preference for Structured Event Logs:** The platform persists minimal, structured session events (`session_events`) capturing state transitions, validated financial fields, and redaction verification timestamps.
> 3. **Pre-Implementation Requirement:** Prior to implementing any optional verbatim transcript storage on Day 2+, institutional compliance and legal stakeholders must formally approve data retention schedules (e.g. 30/90 days) and role-based access-control (RBAC) boundaries.

```sql
-- Minimal structured session events (Preferred default)
CREATE TABLE session_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES voice_sessions(id) ON DELETE CASCADE,
    turn_index INTEGER NOT NULL,
    event_type VARCHAR(50) NOT NULL, -- e.g., 'state_transition', 'entity_confirmed', 'correction_applied'
    structured_payload JSONB NOT NULL DEFAULT '{}'::jsonb, -- Parameter keys & values only, zero conversational filler
    pii_redaction_verified BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT uq_session_event UNIQUE (session_id, turn_index)
);

CREATE INDEX idx_session_events_session_id ON session_events (session_id);

-- Optional consent-gated redacted transcript table (Requires explicit consent & compliance sign-off)
CREATE TABLE optional_redacted_transcripts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES voice_sessions(id) ON DELETE CASCADE,
    turn_index INTEGER NOT NULL,
    speaker VARCHAR(20) NOT NULL CHECK (speaker IN ('agent', 'customer', 'system')),
    utterance_text_redacted TEXT NOT NULL, -- Strictly redacted of names/numbers
    consent_verified BOOLEAN NOT NULL DEFAULT FALSE,
    retention_expires_at TIMESTAMPTZ NOT NULL, -- Enforces automatic rolling deletion
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_optional_transcripts_session ON optional_redacted_transcripts (session_id);
CREATE INDEX idx_optional_transcripts_retention ON optional_redacted_transcripts (retention_expires_at);
```

### 2.4 `qualification_decisions` Table
Immutable audit log of deterministic calculations performed by the policy engine.

```sql
CREATE TABLE qualification_decisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lead_id UUID NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
    session_id UUID REFERENCES voice_sessions(id) ON DELETE SET NULL,
    loan_type VARCHAR(30) NOT NULL,
    declared_income NUMERIC(12, 2), -- Net monthly salary or monthly sales
    declared_existing_emis NUMERIC(12, 2) DEFAULT 0,
    requested_loan_amount NUMERIC(12, 2),
    calculated_foir_percentage NUMERIC(5, 2), -- Computed FOIR % (e.g. 54.50)
    available_emi_capacity NUMERIC(12, 2),
    indicative_ltv_percentage NUMERIC(5, 2),
    business_vintage_years NUMERIC(4, 1),
    average_daily_balance NUMERIC(12, 2),
    screening_status VARCHAR(50) NOT NULL CHECK (screening_status IN (
        'qualified_for_initial_screening',
        'not_qualified_for_initial_screening',
        'needs_more_information',
        'manual_review',
        'unsupported_product_or_lender'
    )),
    policy_rules_applied JSONB NOT NULL DEFAULT '{}'::jsonb,
    evaluated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_decisions_lead_id ON qualification_decisions (lead_id);
CREATE INDEX idx_decisions_screening_status ON qualification_decisions (screening_status);
```

### 2.5 `document_checklists` Table
Captures deterministic document checklists prepared for applicant dispatch.

```sql
CREATE TABLE document_checklists (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lead_id UUID NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
    loan_type VARCHAR(30) NOT NULL,
    mandatory_documents JSONB NOT NULL,
    optional_documents JSONB NOT NULL DEFAULT '[]'::jsonb,
    dispatch_channel VARCHAR(30) NOT NULL DEFAULT 'none' CHECK (dispatch_channel IN ('whatsapp', 'sms', 'none')),
    dispatch_status VARCHAR(30) NOT NULL DEFAULT 'pending' CHECK (dispatch_status IN ('pending', 'sent', 'failed')),
    dispatch_reference_id VARCHAR(100),
    generated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_checklists_lead_id ON document_checklists (lead_id);
```

### 2.6 `callback_requests` Table
Coordinates human loan officer handovers and callback schedules.

```sql
CREATE TABLE callback_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lead_id UUID NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
    session_id UUID REFERENCES voice_sessions(id) ON DELETE SET NULL,
    requested_callback_time TIMESTAMPTZ,
    contact_number_masked VARCHAR(20) NOT NULL,
    customer_preferred_language VARCHAR(20) NOT NULL DEFAULT 'kannada',
    handover_reason VARCHAR(100) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'in_progress', 'resolved', 'cancelled')),
    assigned_officer_id VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    resolved_at TIMESTAMPTZ
);

CREATE INDEX idx_callbacks_status ON callback_requests (status);
CREATE INDEX idx_callbacks_requested_time ON callback_requests (requested_callback_time ASC);
```
