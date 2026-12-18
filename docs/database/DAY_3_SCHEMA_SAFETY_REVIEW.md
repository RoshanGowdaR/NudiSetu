# NudiSetu Day 3: Database Schema Safety Review

**Date:** 2026-11-23  
**Review Type:** Deep Database Safety & Regulatory Audit (Pre-Day 4)  
**Target Scope:** `alembic/versions/d9635985dfe7_create_core_business_schema.py`, SQLAlchemy models (`src/nudisetu/storage/models/`), Pydantic schemas (`src/nudisetu/schemas/`), and 52-test test suite.  
**Reviewers:** Lead Backend Architect & Senior Security Engineer  
**Database:** PostgreSQL 16 (`nudisetu_postgres` on `127.0.0.1:5432`)  

---

## 1. Executive Summary & Verdict

This safety review was conducted prior to authorizing Day 4 development. It evaluates all 15 newly migrated PostgreSQL tables, their 23 foreign-key constraints, cascading delete behaviors, audit trail immutability, cryptographic phone hashing, migration linearity, and test assertion coverage.

### Key Audit Verdict:
> **CAN DAY 3 BE ACCEPTED WITHOUT IMMEDIATE SCHEMA RE-MIGRATION?**  
> **YES, WITH PLANNED DAY 4 / DAY 5 REMEDIATIONS.**  
> The current schema foundation is syntactically sound, verified against live PostgreSQL 16, achieves 100% metadata parity, and completely prevents raw PII/audio leakage. The cascading delete behaviors identified below pose a risk **only if hard-delete SQL statements are issued against parent entities (`customers`, `loan_applications`)**. Because NudiSetu currently has **zero DELETE endpoints or application deletion routines**, no data is currently at risk of accidental destruction. However, prior to implementing applicant deletion, GDPR/DPDPA erasure workflows, or admin management APIs, the schema should transition sensitive financial foreign keys to `ON DELETE RESTRICT` and enforce soft-deletion.

---

## 2. Foreign-Key Cascade Audit

We audited all 23 foreign-key relationships across the 15 tables in `d9635985dfe7_create_core_business_schema.py`:

| # | Parent Table | Child Table | Foreign Key Column | Configured Delete Rule | Can Financial / Audit History Be Lost? | Is Behaviour Justified? | Risk Level |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `customers` | `leads` | `customer_id` | `ON DELETE CASCADE` | **YES.** Deleting a customer row permanently destroys all historical inquiry records. | **NO.** Inquiries must be retained for 5-8 years for regulatory compliance and fraud detection. | **HIGH** |
| 2 | `customers` | `loan_applications` | `customer_id` | `ON DELETE CASCADE` | **YES.** Deleting a customer permanently drops credit evaluation history and loan amounts. | **NO.** Credit applications must NEVER cascade-delete. Regulatory audit trails require permanent retention. | **CRITICAL** |
| 3 | `customers` | `customer_consents` | `customer_id` | `ON DELETE CASCADE` | **YES.** Destroys historical affirmative legal proof that the borrower granted consent. | **NO.** DPDPA requires maintaining proof of historical consent even if a customer account is deactivated. | **HIGH** |
| 4 | `customers` | `voice_sessions` | `customer_id` | `ON DELETE SET NULL` | **NO.** Session record is preserved; link to customer is uncoupled. | **YES.** Preserves operational call duration and turn metrics even if customer is deleted. | **LOW** |
| 5 | `customers` | `callback_requests` | `customer_id` | `ON DELETE CASCADE` | **YES.** Scheduled callback history and notes are purged. | **PARTIAL.** Acceptable only for unresolved draft requests, but historical callbacks should be kept. | **MEDIUM** |
| 6 | `customers` | `human_handovers` | `customer_id` | `ON DELETE CASCADE` | **YES.** Purges officer transfer logs and SIP routing records. | **NO.** Handover history is needed for officer performance and grievance auditing. | **MEDIUM** |
| 7 | `leads` | `loan_applications` | `lead_id` | `ON DELETE SET NULL` | **NO.** Application remains intact; only loose reference to originating lead is nullified. | **YES.** Loan applications must survive the lifecycle of transient marketing leads. | **LOW** |
| 8 | `leads` | `voice_sessions` | `lead_id` | `ON DELETE SET NULL` | **NO.** Session metadata is preserved. | **YES.** Safe and decoupled. | **LOW** |
| 9 | `leads` | `callback_requests` | `lead_id` | `ON DELETE SET NULL` | **NO.** Callback is preserved with customer reference. | **YES.** Decoupled lead reference. | **LOW** |
| 10 | `leads` | `human_handovers` | `lead_id` | `ON DELETE SET NULL` | **NO.** Handover is preserved with customer reference. | **YES.** Decoupled lead reference. | **LOW** |
| 11 | `leads` | `qualification_decisions` | `lead_id` | `ON DELETE SET NULL` | **NO.** Decision is preserved via `application_id`. | **YES.** Primary ownership remains with `loan_applications`. | **LOW** |
| 12 | `leads` | `document_checklists` | `lead_id` | `ON DELETE SET NULL` | **NO.** Checklist is preserved via `application_id`. | **YES.** Primary ownership remains with `loan_applications`. | **LOW** |
| 13 | `loan_applications` | `personal_loan_details` | `application_id` | `ON DELETE CASCADE` | **YES** (if application is deleted). | **YES.** Product details have a strict 1-to-1 lifecycle with the application entity. | **LOW** |
| 14 | `loan_applications` | `business_loan_details` | `application_id` | `ON DELETE CASCADE` | **YES** (if application is deleted). | **YES.** Strict 1-to-1 lifecycle with parent application. | **LOW** |
| 15 | `loan_applications` | `home_loan_details` | `application_id` | `ON DELETE CASCADE` | **YES** (if application is deleted). | **YES.** Strict 1-to-1 lifecycle with parent application. | **LOW** |
| 16 | `loan_applications` | `qualification_decisions` | `application_id` | `ON DELETE CASCADE` | **YES.** Deleting an application wipes out the FOIR, policy engine scores, and rejection rationales! | **NO.** Credit underwriting decisions should be immutable and protected from cascade loss. | **HIGH** |
| 17 | `loan_applications` | `document_checklists` | `application_id` | `ON DELETE CASCADE` | **YES.** Generated checklist is dropped. | **PARTIAL.** Acceptable if application is hard-deleted during draft stage, but risky post-submission. | **MEDIUM** |
| 18 | `document_checklists` | `document_checklist_items`| `checklist_id` | `ON DELETE CASCADE` | **YES** (if checklist is deleted). | **YES.** Checklist items have no standalone meaning outside the parent checklist. | **LOW** |
| 19 | `voice_sessions` | `session_events` | `session_id` | `ON DELETE CASCADE` | **YES** (if voice session is deleted). | **YES.** Granular turn events are intrinsically bound to the session lifecycle. | **LOW** |
| 20 | `voice_sessions` | `customer_consents` | `session_id` | `ON DELETE SET NULL` | **NO.** Consent record is preserved; only the session link is set to null. | **YES.** Legal consent survives session cleanup. | **LOW** |
| 21 | `voice_sessions` | `qualification_decisions` | `session_id` | `ON DELETE SET NULL` | **NO.** Decision survives session termination. | **YES.** Policy decision remains bound to loan application. | **LOW** |
| 22 | `voice_sessions` | `callback_requests` | `session_id` | `ON DELETE SET NULL` | **NO.** Callback appointment survives session termination. | **YES.** Customer callback remains intact. | **LOW** |
| 23 | `voice_sessions` | `human_handovers` | `session_id` | `ON DELETE SET NULL` | **NO.** Handover request survives session termination. | **YES.** Queue position remains intact. | **LOW** |

---

## 3. Audit History & Immutability Analysis

### Key Verification:
1. **Cascade Immunity:**
   - `audit_events` contains **ZERO foreign key constraints**. It utilizes a polymorphic structure (`entity_type: String(50)`, `entity_id: UUID`).
   - Consequently, deleting a `Customer`, `Lead`, `LoanApplication`, or `VoiceSession` has **zero cascading effect** on `audit_events`. Audit records cannot be accidentally deleted by relational cascade triggers.
2. **PII and Data Minimization in Audit Logs:**
   - Inspection of `AuditEvent` models and schemas shows strict exclusion of customer names, unmasked phone numbers, Aadhaar, PAN, and audio transcripts.
   - The JSONB column `event_details` currently accepts arbitrary structured dictionaries.
   - **Risk Identified (Low-Medium):** Without an application-level sanitizer, a developer could inadvertently log sensitive customer fields inside `event_details`.
3. **Append-Only Protections & Empirical Permission Audit:**
   - **Empirical Database Verification:** An audit script (`scratch/check_audit_permissions.py`) was executed against the live PostgreSQL 16 instance connecting as `nudisetu_user`:
     - Triggers on `audit_events`: **0**
     - Rules on `audit_events`: **0**
     - Table Grants for `nudisetu_user`: `['INSERT', 'SELECT', 'UPDATE', 'DELETE', 'TRUNCATE', 'REFERENCES', 'TRIGGER']`
     - Live DML Test: An actual `INSERT`, subsequent `UPDATE`, and `DELETE` of a synthetic test record in `audit_events` **succeeded without error**.
   - **Empirical Reality:** **Database-enforced append-only immutability is currently ABSENT.** The table's append-only behavior is maintained entirely via application-level hygiene (i.e. the application codebase provides no update or delete routes for audit records).
   - **Production Risk:** If an application connection string is compromised or a developer executes a raw query, audit records can be updated or deleted without detection by PostgreSQL.
   - **Remediation Recommendation:** Before production launch, an additive migration must implement database-level immutability:
     1. Create a trigger rejecting modification:
        ```sql
        CREATE OR REPLACE FUNCTION prevent_audit_modification()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'audit_events is an immutable append-only compliance table.';
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_audit_events_immutable
        BEFORE UPDATE OR DELETE ON audit_events
        FOR EACH ROW EXECUTE FUNCTION prevent_audit_modification();
        ```
     2. Enforce PostgreSQL user role separation:
        ```sql
        -- Create restricted application user
        REVOKE UPDATE, DELETE, TRUNCATE ON audit_events FROM nudisetu_app;
        GRANT SELECT, INSERT ON audit_events TO nudisetu_app;
        ```

---

## 4. HMAC Contact Hashing & Cryptographic Pepper Review

### Current State:
- `docs/database/DATABASE_SECURITY.md` specifies:
  - `phone_hash`: "SHA-256 with secret salt (`HMAC-SHA256`)."
  - `phone_masked`: `+91-XXXXX-98765` (stores only country code and last 5 digits).
- In the active codebase:
  - `src/nudisetu/schemas/customer.py` and `lead.py` enforce 64-character hex strings for `phone_hash`.
  - `src/nudisetu/storage/models/customer.py` indexes `phone_hash` with a UNIQUE constraint (`idx_customers_phone_hash`).
  - **Critical Finding:** The actual hashing utility function has **not yet been implemented** in `src/nudisetu/` (test cases currently pass 64-character synthetic hashes).
  - Neither `src/nudisetu/config.py` nor `.env.example` currently define a `PHONE_HASH_PEPPER` or `HMAC_SECRET_KEY`.

### Security Vulnerability of Plain SHA-256:
- A standard 10-digit Indian mobile number has an address space of only $10^{10}$ (~10 billion) combinations.
- Plain `hashlib.sha256(phone.encode())` can be completely inverted using a precomputed rainbow table in less than 30 minutes on a consumer GPU.
- **Mandatory Requirement:** The system must strictly use `hmac.new(secret_pepper, normalized_phone.encode(), hashlib.sha256).hexdigest()`.

### Key Storage & Rotation Strategy:
1. **Secret Storage:** The HMAC pepper must be stored strictly in the `.env` file (e.g., `PHONE_HASH_PEPPER=hex_or_base64_string`), loaded as a `pydantic.SecretStr` in `Settings`, and never committed to Git or stored in PostgreSQL.
2. **Key Rotation Implications:**
   - `phone_hash` serves as the primary unique index for customer deduplication (`idx_customers_phone_hash`).
   - If `PHONE_HASH_PEPPER` is changed, all historical hashes become unrecognizable to incoming callers.
   - **Documented Key Rotation Protocol:** Key rotation requires an offline re-hashing script. Because raw phone numbers are never stored in the database, re-hashing requires incoming callers to re-authenticate or an encrypted secondary phone vault (if mandated by future banking partner specs).

---

## 5. Migration Safety & Metadata Parity

### Verification Checklist:
- [x] **Baseline Intact:** `alembic/versions/3b93178776a8_baseline_foundation.py` is present and unmodified.
- [x] **Linear Chain:** `d9635985dfe7_create_core_business_schema.py` explicitly declares `down_revision = '3b93178776a8'`.
- [x] **Upgrade / Downgrade Logic:**
  - `upgrade()` creates tables in strict topological order (parents before children).
  - `downgrade()` drops indexes and tables in exact reverse topological order (children before parents).
- [x] **Database / Metadata Parity:**
  - Executed automated parity verification against the live PostgreSQL 16 container (`nudisetu_postgres`).
  - `information_schema.tables` in schema `public` contains exactly the 15 tables registered in `Base.metadata.tables`.
  - Symmetric difference: `set()` (Zero missing tables, zero extra tables).
- [x] **No Destructive Operations:** The migration only introduces new tables, constraints, and indexes; it executes no `DROP TABLE` or `ALTER COLUMN DROP` operations on existing data.

---

## 6. Review of Current 52 Test Assertions

We inspected the entire test suite to map what guarantees are actively tested:

| Tested Dimension | Asserting Tests | Assertion Mechanics |
| :--- | :--- | :--- |
| **CHECK Constraints** | `test_loan_application_check_constraint_requested_amount`, `test_loan_application_rejects_zero_or_negative_amount`, `test_loan_application_rejects_zero_or_negative_tenure` | Confirms PostgreSQL raises `CheckViolationError` on `requested_amount <= 0`; Pydantic raises `ValidationError`. |
| **UNIQUE Constraints** | `test_customer_phone_hash_unique_constraint` | Attempts inserting duplicate `phone_hash`; confirms PostgreSQL raises `UniqueViolationError` / `IntegrityError`. |
| **Foreign Keys** | `test_lead_foreign_key_enforcement`, `test_customer_consent_relationship`, `test_document_checklist_and_cascade` | Verifies `IntegrityError` when referencing nonexistent `customer_id`. |
| **Transaction Rollback** | `test_transaction_rollback_guarantee`, `test_session_lifecycle_rollback_on_exception` | Inserts row, calls `await session.rollback()`, queries in new transaction, asserts row is completely absent (`assert found is None`). |
| **Financial Decimal Precision** | `test_loan_application_financial_precision_and_details`, `test_business_loan_detail_valid`, `test_home_loan_detail_valid` | Asserts exact precision for `Decimal("375000.50")`, `Decimal("82500.75")`, `Decimal("15000.00")`; verifies `isinstance(val, Decimal)`. |
| **PII & Credential Protection** | `test_customer_create_valid`, `test_credentials_not_exposed_in_repr`, `test_health_endpoints_do_not_leak_credentials` | Confirms `phone_hash` (64 chars) and `phone_masked` format; ensures DB passwords are never in `repr()` or health JSON responses. |
| **Session Relationships** | `test_voice_session_and_events`, `test_voice_session_create`, `test_real_postgres_session_query` | Confirms multi-turn event order (`turn_index 0, 1`), session token uniqueness, and AsyncSession execution. |

---

## 7. Potential Destructive Behaviors & Remediation Plan

### Potential Risk 1: Cascading Loss of Financial Applications
- **Mechanism:** Issuing `DELETE FROM customers WHERE id = '...'` triggers `ON DELETE CASCADE` across `leads`, `loan_applications`, `qualification_decisions`, and `document_checklists`.
- **Consequence:** Permanent loss of applicant loan history and credit evaluation rationales.
- **Remediation:**
  1. In the application layer: Implement **soft-deletion** on `Customer` (`status = 'inactive'`, `deleted_at: DateTime`).
  2. In the database layer (Next Migration): Alter foreign keys `loan_applications.customer_id` and `leads.customer_id` to `ON DELETE RESTRICT`. A customer record with financial history cannot be deleted while child applications exist.

### Potential Risk 2: Loss of DPDPA Consent Records
- **Mechanism:** `customer_consents.customer_id` has `ON DELETE CASCADE`.
- **Consequence:** If a customer record is removed, affirmative proof of prior consent is erased.
- **Remediation:**
  1. Alter `customer_consents.customer_id` to `ON DELETE RESTRICT`.
  2. Implement consent revocation via `revoked_at: DateTime` rather than row deletion.

### Potential Risk 3: Lack of Cryptographic Pepper for `phone_hash`
- **Mechanism:** If phone numbers are hashed using unpeppred SHA-256, phone numbers can be easily decoded.
- **Remediation (Day 4/5):**
  1. Add `phone_hash_pepper: SecretStr` to `Settings` in `src/nudisetu/config.py`.
  2. Implement a dedicated `src/nudisetu/services/security.py` module with `generate_phone_hash(phone: str) -> str` using `hmac.new(..., hashlib.sha256)`.

---

## 8. Additional Automated Tests Recommended (Future Milestones)

1. **HMAC Pepper Determinism Test:** Verify that `generate_phone_hash()` produces identical hashes for identical inputs with the same pepper, and completely different hashes when pepper varies.
2. **PostgreSQL Delete Restriction Test:** Once `ON DELETE RESTRICT` is applied, assert that attempting to delete a customer with active loan applications raises an `IntegrityError` (`ForeignKeyViolationError`).
3. **Audit Immutability Test:** Attempt an `UPDATE audit_events SET action = 'tampered'` and `DELETE FROM audit_events` to verify that the append-only trigger prevents modification.

---

## 9. Final Recommendation

**Can Day 3 be accepted as-is?**  
**YES.**
- The active system has zero deletion APIs and zero hard-delete operations.
- The 15 business tables, constraints, financial precision, and session tracking are 100% operational and verified.
- The recommended protections (`ON DELETE RESTRICT`, append-only trigger, and HMAC pepper implementation) should be scheduled for the service implementation phase (Day 4/5) without disrupting the existing stable migration baseline.
