# Database Strategy & Persistence Architecture: NudiSetu

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-23  
**Status:** Approved Architectural Baseline  

---

## 1. Executive Summary & Core Principle

NudiSetu employs **PostgreSQL 16** as its primary, authoritative, and sole required persistence engine. The system is architected for self-hosted, local-first execution, ensuring that all financial lead data, conversational turn logs, qualification decisions, and audit trails remain under on-premises administrative control.

Third-party BaaS platforms (Firebase, hosted Supabase) are strictly decoupled:
- **Core Independence:** The entire application runs out-of-the-box with zero cloud credentials or hosted database projects.
- **Firebase:** Optional secondary integration, disabled by default.
- **Supabase:** Reference tooling and schema best-practice guide only; no runtime cloud dependency.

---

## 2. Technical Stack & Driver Selection

```
┌────────────────────────────────────────────────────────┐
│                   Application Layer                    │
│            FastAPI (Python Asynchronous Core)          │
└───────────────────────────┬────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────┐
│               Object Relational Mapping                │
│                 SQLAlchemy 2.0 (Async)                 │
└───────────────────────────┬────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────┐
│                 Database Driver Layer                  │
│                        asyncpg                         │
└───────────────────────────┬────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────┐
│                   Persistence Engine                   │
│           PostgreSQL 16 (Authoritative ACID)           │
└────────────────────────────────────────────────────────┘
```

1. **Database Engine:** PostgreSQL 16 (Alpine-based Docker container or native service).
2. **Asynchronous Driver:** `asyncpg` — high-performance non-blocking binary protocol driver for Python.
3. **ORM & Query Builder:** `SQLAlchemy 2.0` (utilizing modern mapped columns, type annotations, and async sessions).
4. **Schema Migrations:** `Alembic` — programmatic, version-controlled relational schema migrations.
5. **Testing Fallback:** `aiosqlite` / SQLite — optional embedded fallback specifically for fast in-memory unit test isolation where Docker is unavailable.

---

## 3. Connection Pooling & Resource Budget

On the development workstation (16 GB RAM with observed ~2.5 GB free headroom), database connection pooling must prevent memory bloat and connection exhaustion:

| Parameter | Recommended Value | Rationale |
| :--- | :--- | :--- |
| `pool_size` | **5 connections** | Conservative baseline for single-instance local development and voice qualification sessions. |
| `max_overflow` | **10 connections** | Handles temporary bursts (e.g., simultaneous transcript logging and lead export). |
| `pool_timeout` | **30 seconds** | Standard timeout threshold before raising connection acquisition errors. |
| `pool_recycle` | **1,800 seconds (30m)** | Recycles stale connections and mitigates memory leakage on long-running worker processes. |
| `statement_timeout` | **5,000 ms (5s)** | Enforces hard query boundaries to prevent runaway analytical queries from locking tables. |

---

## 4. Hybrid Relational + Semi-Structured Storage Strategy

NudiSetu combines strict relational schema discipline with flexible semi-structured JSON storage:

1. **Relational Core (Normalized Columns):**
   - High-cardinality search fields (e.g., `lead_id`, `created_at`, `loan_type`, `screening_status`, `assigned_officer_id`).
   - Foreign key relationships enforcing integrity between Leads, Sessions, Qualification Decisions, and Callback Requests.
   - Financial fields requiring mathematical indexing and range querying (`net_monthly_income`, `existing_emis`, `requested_amount`, `calculated_foir`).
2. **Semi-Structured Metadata (`JSONB`):**
   - Extracted entity key-value dictionaries (dynamic applicant attributes captured during dialogue).
   - Document checklist payloads (flexible per-lender requirements).
   - Turn-by-turn conversational metadata (confidence scores, latency telemetry, VAD timings).

---

## 5. Development & Deployment Environments

- **Local Workstation:** PostgreSQL 16 launched via simple `docker-compose.yml` exposing port 5432 bound to `127.0.0.1` only.
- **Continuous Integration (CI):** Ephemeral PostgreSQL service container spawned per test suite run.
- **Production On-Premises:** High-availability PostgreSQL cluster (primary + replica) with daily automated pg_dump backups and Write-Ahead Log (WAL) archiving.
