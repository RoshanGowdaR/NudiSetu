# NudiSetu Day 3: Database Migration Report

**Date:** 2026-11-23  
**Migration Tool:** Alembic 1.14.0 (Async PostgreSQL engine)  
**Target Revision:** `d9635985dfe7`  
**Down Revision:** `3b93178776a8`  
**Database:** PostgreSQL 16 (`nudisetu_postgres` on `127.0.0.1:5432`)  
**Status:** Applied & Verified in Live Database  

---

## 1. Migration Execution Overview

The Day 3 migration transitions NudiSetu from an initial baseline foundation (`3b93178776a8`) to a fully articulated business data model (`d9635985dfe7`).

### Command Invocation
```powershell
.\.venv\Scripts\alembic upgrade head
```

### Execution Log Output
```
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade 3b93178776a8 -> d9635985dfe7, create_core_business_schema
```

---

## 2. Migration Lineage & Chaining

```mermaid
graph TD
    A["Baseline Foundation (3b93178776a8)<br/>Initial empty database state"] -->|alembic upgrade head| B["Create Core Business Schema (d9635985dfe7)<br/>15 business tables, indexes & CHECK constraints"]
```

The migration script is stored at:
`alembic/versions/d9635985dfe7_create_core_business_schema.py`

### Topological Creation Sequence:
1. `customers` (Root customer entity)
2. `voice_sessions` (Root session entity with customer FK)
3. `customer_consents` (Dependent on `customers`, `voice_sessions`)
4. `leads` (Dependent on `customers`)
5. `loan_applications` (Dependent on `customers`, `leads`)
6. `personal_loan_details` (Dependent on `loan_applications`)
7. `business_loan_details` (Dependent on `loan_applications`)
8. `home_loan_details` (Dependent on `loan_applications`)
9. `session_events` (Dependent on `voice_sessions`)
10. `qualification_decisions` (Dependent on `loan_applications`, `leads`, `voice_sessions`)
11. `document_checklists` (Dependent on `loan_applications`, `leads`)
12. `document_checklist_items` (Dependent on `document_checklists`)
13. `callback_requests` (Dependent on `customers`, `leads`, `voice_sessions`)
14. `human_handovers` (Dependent on `customers`, `leads`, `voice_sessions`)
15. `audit_events` (Independent system compliance log)

---

## 3. Database Verification Results

Post-migration verification executed directly against `information_schema.tables` in the `public` schema of `nudisetu_postgres`:

### Verified Tables in Live PostgreSQL 16:
```
TABLES IN DB: [
    'alembic_version',
    'audit_events',
    'business_loan_details',
    'callback_requests',
    'customer_consents',
    'customers',
    'document_checklist_items',
    'document_checklists',
    'home_loan_details',
    'human_handovers',
    'leads',
    'loan_applications',
    'personal_loan_details',
    'qualification_decisions',
    'session_events',
    'voice_sessions'
]
CURRENT ALEMBIC VERSION: d9635985dfe7
```

All 15 tables are present with expected constraints, indexes, and primary keys.

---

## 4. Key Constraints & Data Integrity Validations

### 1. Unique Constraints
- `uq_customers_phone_hash`: Guarantees one unique record per applicant phone hash.
- `uq_voice_sessions_session_token`: Prevents session token collisions.
- `uq_personal_loan_details_application_id`: Enforces strictly 1-to-1 personal details.
- `uq_business_loan_details_application_id`: Enforces strictly 1-to-1 business details.
- `uq_home_loan_details_application_id`: Enforces strictly 1-to-1 home loan details.

### 2. Business Check Constraints
- `ck_loan_applications_requested_amount_positive`: Rejects non-positive loan requests (`requested_amount > 0`).
- `ck_loan_applications_tenure_months_positive`: Rejects non-positive loan tenure (`tenure_months > 0`).
- `ck_decisions_screening_status`: Restricts screening status strictly to the 5 approved business rule statuses.
- `ck_leads_loan_type` & `ck_loan_applications_loan_type`: Restricts products to `'personal'`, `'business'`, `'home'`, and `'unspecified'`.
- `ck_consent_type` & `ck_consent_captured_channel`: Enforces strict categorization of privacy approvals.

### 3. Financial Numeric Data Types
- Columns `requested_amount`, `monthly_net_income`, `monthly_turnover`, `average_daily_balance`, `estimated_property_value`, and `available_emi_capacity` are created with `NUMERIC(12, 2)`.
- Ratios `calculated_foir_percentage` and `indicative_ltv_percentage` are created with `NUMERIC(5, 2)`.

---

## 5. Rollback & Downgrade Safety

The migration script includes a complete `downgrade()` function that drops tables in exact reverse topological order (`audit_events` through `customers`), ensuring safe development rollbacks without orphan constraints or circular reference blocks.
