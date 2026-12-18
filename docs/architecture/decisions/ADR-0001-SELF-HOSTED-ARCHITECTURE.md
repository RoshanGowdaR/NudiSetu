# ADR-0001: Self-Hosted Architecture & Persistence Strategy: Local PostgreSQL vs Self-Hosted Supabase

**Date:** 2026-11-23  
**Status:** Accepted  
**Deciders:** Lead Software Architect, DevOps Engineer, Systems Engineer  

---

## 1. Context and Problem Statement

NudiSetu is designed as a self-hosted, on-premises AI voice-agent platform for financial services. The system requires durable persistence for:
1. Loan lead metadata and applicant profiles.
2. Conversation session history and redacted audit transcripts.
3. Deterministic preliminary screening logs and FOIR/LTV calculations.
4. Human handover queues and callback appointment schedules.

The development machine is a Windows 11 workstation with an NVIDIA RTX 3050 (6 GB VRAM) and 16 GB system RAM (with only ~2.50 GB free memory observed during the Day 1 environment audit).

We must establish the foundational persistence architecture and evaluate whether a **Standalone Local PostgreSQL 16** deployment or a **Locally Self-Hosted Supabase Stack** provides the superior architectural foundation for NudiSetu.

---

## 2. Decision Drivers

1. **Hardware & Memory Footprint:** The host workstation has 16 GB total RAM with high background memory pressure (~2.5 GB free). The persistence layer must not compete with GPU memory or induce OS memory paging alongside local STT, LLM, and TTS models.
2. **Strict Self-Hosting Mandate:** All customer data must reside locally on-premises. Zero cloud credentials or external cloud project dependencies are permitted.
3. **Operational Simplicity & Reproducibility:** The database must initialize cleanly via simple Docker Compose or local script without complex multi-container orchestration.
4. **Deterministic Schema Migration:** Full programmatic control over migrations, table structures, and indexing using standard database migration frameworks (Alembic / SQL scripts).
5. **Future Compatibility:** Ability to leverage Supabase Studio or Postgres extensions (pgvector for semantic search) later without breaking data abstractions.

---

## 3. Considered Options

- **Option A: Standalone Local PostgreSQL 16 (Containerized via Docker Compose or Native Windows Service)**
- **Option B: Locally Self-Hosted Supabase Stack (Multi-Container via Docker Compose)**
- **Option C: Managed Cloud Supabase Project**

---

## 4. In-Depth Comparative Evaluation

| Evaluation Criteria | Option A: Standalone PostgreSQL 16 | Option B: Self-Hosted Supabase Stack | Option C: Managed Cloud Supabase |
| :--- | :--- | :--- | :--- |
| **System Memory Usage** | **Very Low** (~60–120 MB RAM) | **High** (~1.5–2.5 GB RAM across 8+ containers) | **Zero Host RAM** (Cloud hosted) |
| **Container Count** | **1 container** (`postgres:16-alpine`) | **8 to 12 containers** (Postgres, PostgREST, GoTrue, Kong, Studio, Realtime, Storage, Vector, etc.) | **0 local containers** |
| **Suitability for 6 GB GPU / 16 GB RAM Host** | **Excellent:** Leaves maximum RAM for Python runtime, STT, and LLM inference. | **High Risk of OOM:** Would consume nearly all remaining 2.5 GB free RAM, causing OS thrashing. | N/A (Disqualified by on-premises mandate) |
| **Self-Hosting Compliance** | **100% On-Premises & Air-Gapped.** No cloud dependencies. | **100% On-Premises**, but complex local microservice footprint. | **Fails Compliance:** Cloud hosted, requires third-party credentials. |
| **Schema Migration Control** | **Deterministic:** Managed via standard Python Alembic / SQL scripts. | **Mixed:** Uses GoTrue/Kong schema layers alongside Supabase migrations. | Managed via cloud dashboard/CLI. |
| **Realtime Subscriptions** | Implemented via standard FastAPI WebSockets or Postgres `LISTEN/NOTIFY`. | Built-in via Supabase Realtime container. | Built-in. |
| **Operational Startup Time** | $< 2$ seconds. | $30\text{--}60$ seconds cold start. | Instant (cloud). |

---

## 5. Architectural Decision

**We decide to adopt Option A: Standalone Local PostgreSQL 16 (utilizing standard asyncpg and SQLAlchemy 2.0 / Alembic) as the primary persistence layer for NudiSetu.**

### Rationale:
1. **Memory Preservation:** A single lightweight PostgreSQL 16 container consumes under 100 MB of system RAM. On our audited workstation (which has only ~2.5 GB free RAM), running the full self-hosted Supabase microservice suite (Kong, GoTrue, PostgREST, Realtime, Studio, Storage) would exhaust available RAM and crash or severely degrade local voice inference models.
2. **Clean Separation of Concerns:** NudiSetu's backend is a high-performance asynchronous FastAPI service. FastAPI natively handles session WebSockets, business authentication, and deterministic routing. Introducing PostgREST and Kong adds unnecessary layers of indirection for an internal voice pipeline.
3. **No Lock-In:** Because Supabase is fundamentally built on PostgreSQL, all schemas, indexes, and tables authored for standalone PostgreSQL 16 remain 100% forward-compatible with Supabase. If dedicated high-RAM edge servers are provisioned in the future, transitioning to self-hosted Supabase requires zero schema re-engineering.
4. **Cloud Supabase Disqualification:** Option C is rejected because it directly violates NudiSetu's mandatory self-hosting and zero-external-PII compliance requirements.

---

## 6. Implementation & Operational Guidelines

1. **Docker Compose Definition:** A lightweight `docker-compose.yml` will be maintained in the repository defining an isolated `postgres:16-alpine` service with local volume persistence.
2. **Application Connectivity:** The Python application will interface with PostgreSQL via `asyncpg` and `SQLAlchemy 2.0` in `nudisetu.storage`.
3. **Local Dev Fallback:** For lightweight unit testing or environments where Docker Desktop is not actively running, an embedded SQLite fallback mode (`sqlite+aiosqlite`) will be supported for zero-dependency test execution.
4. **Migration Tooling:** Database migrations will be managed deterministically using Alembic under `src/nudisetu/storage/migrations/`.

---

## 7. Consequences & Trade-offs

- **Positive:**
  - Guaranteed stability on 16 GB RAM workstations running concurrent AI models.
  - Zero cloud credential dependencies or network egress.
  - Instantaneous startup and fast test tear-down cycles.
- **Negative / Trade-offs:**
  - Does not include the Supabase Studio web UI out of the box (mitigated by using pgAdmin, DBeaver, or simple CLI tools for database inspection).
  - Real-time client updates must use FastAPI WebSockets rather than Supabase Realtime client libraries (which is already native to our audio streaming architecture).
