# Database Security & Data Protection Policy: NudiSetu

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-23  
**Status:** Approved Security Baseline  

---

## 1. Threat Model & Security Objectives

NudiSetu processes conversational financial lead data. The database security architecture guarantees:
1. **Confidentiality:** Customer financial disclosures, income parameters, and contact identifiers are protected from unauthorized internal or external access.
2. **Integrity:** Qualification decision audit records are tamper-resistant and append-only.
3. **Availability:** The persistence engine operates within defined host memory boundaries without resource starvation.
4. **Data Minimization:** No unnecessary PII, unhashed government identifiers, or raw voice recordings are persisted.

---

## 2. PII Protection, Masking & Pseudonymization

| Data Field | Storage Format | Redaction / Masking Rule |
| :--- | :--- | :--- |
| **Phone Number** | `phone_hash` + `phone_masked` | `phone_hash`: SHA-256 with secret salt (`HMAC-SHA256`).<br>`phone_masked`: `+91-XXXXX-98765` (stores only country code and last 5 digits). |
| **Applicant Name** | `applicant_name` | Masked in exported logs and non-privileged views (e.g. `R****h K***r`). |
| **Aadhaar / PAN** | **NEVER STORED** | **Strict Prohibitive Rule:** Aadhaar and PAN numbers are not collected over voice. If spoken, they are scrubbed by the Output Response Guard before database write. |
| **Transcripts** | `utterance_text_redacted` | Scanned by regex filter. Any 10-character alphanumeric sequences (PAN patterns) or 12-digit numeric sequences (Aadhaar patterns) are replaced with `[REDACTED]`. |
| **Salaries / EMIs** | Numeric (Decimal) | Encrypted at rest; restricted to authorized loan officer dashboards. |

---

## 3. Least-Privilege Database Roles (RBAC)

PostgreSQL security separates application runtime operations from administrative schema migrations:

```sql
-- 1. Administrative Role (Used strictly during CI/CD or manual Alembic migrations)
CREATE ROLE nudisetu_migrator WITH LOGIN PASSWORD 'CHANGE_IN_PRODUCTION_MIGRATOR_PW';
GRANT ALL PRIVILEGES ON DATABASE nudisetu_db TO nudisetu_migrator;

-- 2. Application Runtime Role (Used by FastAPI backend)
CREATE ROLE nudisetu_app WITH LOGIN PASSWORD 'CHANGE_IN_PRODUCTION_APP_PW';
GRANT CONNECT ON DATABASE nudisetu_db TO nudisetu_app;
GRANT USAGE ON SCHEMA public TO nudisetu_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO nudisetu_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO nudisetu_app;
-- Explicitly revoke DDL permissions to prevent runtime schema alteration
REVOKE CREATE ON SCHEMA public FROM nudisetu_app;

-- 3. Read-Only Reporting Role (Used by external analytics/BI if provisioned)
CREATE ROLE nudisetu_readonly WITH LOGIN PASSWORD 'CHANGE_IN_PRODUCTION_RO_PW';
GRANT CONNECT ON DATABASE nudisetu_db TO nudisetu_readonly;
GRANT USAGE ON SCHEMA public TO nudisetu_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO nudisetu_readonly;
```

---

## 4. Network Isolation & Access Boundaries

1. **Localhost Binding:** In development and standalone local deployments, PostgreSQL is bound strictly to `127.0.0.1` (`localhost`). Under no circumstances is port 5432 bound to `0.0.0.0` or exposed across public network adapters.
2. **Container Network Isolation:** When deployed via Docker Compose, the database container communicates over a private internal bridge network (`nudisetu-internal`). Only the application container has network route access to the database container.
3. **Transport Encryption:** All client-to-database connections in production require TLS 1.3 encryption (`sslmode=require` or `sslmode=verify-full`).

---

## 5. Audit Logging, Transcript Governance & Retention Policy

- **Immutability of Decisions:** Rows in `qualification_decisions` are append-only. Update and delete privileges on `qualification_decisions` are revoked from the standard application role after insertion.
- **Transcript Governance & Minimal Records Protocol:**
  - **Minimal Records Preferred:** The platform prioritizes minimal structured state event logs (`session_events`) over verbatim conversational text to prevent data bloat and accidental PII retention.
  - **Strict Consent-Gating:** Verbatim conversational dialogue is never stored without explicit, recorded customer consent.
  - **Pre-Implementation Requirement:** Institutional data-retention schedules (e.g. 30/90-day rolling TTL), cryptographically verified redaction routines, and role-based access controls must be formally defined and signed off by authorized compliance stakeholders prior to implementing any transcript persistence service on Day 2+.
- **Backup Encryption:** Automated database dumps (`pg_dump`) must be encrypted via GPG/AES-256 before storage in backup directories.
