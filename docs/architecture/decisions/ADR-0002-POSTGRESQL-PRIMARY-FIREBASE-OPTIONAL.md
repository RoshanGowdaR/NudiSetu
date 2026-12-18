# ADR-0002: PostgreSQL 16 as Primary Authoritative Database with Optional Decoupled Firebase Integration

**Date:** 2026-11-23  
**Status:** Accepted  
**Deciders:** Lead Software Architect, Systems Engineer, DevOps Engineer  

---

## 1. Context and Problem Statement

Following the initial Day 1 architectural exploration (ADR-0001), the final persistence strategy for NudiSetu must be codified with absolute clarity regarding data ownership, developer tooling, and third-party cloud boundaries.

The core application requires:
1. ACID-compliant transactional persistence for lead records, qualification decisions, conversation state logs, and audit trails.
2. Complete independence from mandatory cloud services or third-party proprietary backends.
3. High-throughput local execution within host memory constraints.
4. An optional, decoupled path for real-time mobile push notifications, client dashboard sync, or event streaming (e.g. Firebase) without introducing hard runtime dependencies.
5. Clarification of Supabase's role in the development ecosystem.

---

## 2. Final Architectural Decisions

### 2.1 PostgreSQL 16 as the Primary & Authoritative Database
- **PostgreSQL 16** is the **sole authoritative system of record** for all NudiSetu data:
  - Lead entities, applicant financial disclosures, and screening statuses.
  - Conversational session states, turn history, and redacted audit transcripts.
  - Deterministic qualification calculation results and loan policy audit logs.
  - Human loan officer triage queues and callback appointment records.
- All core business logic, deterministic policy execution, and CRM persistence interface directly with PostgreSQL via an asynchronous database engine (`asyncpg` + `SQLAlchemy 2.0`).

### 2.2 Firebase as an Optional, Decoupled Integration (Disabled by Default)
- **Status:** Optional auxiliary integration, strictly **disabled by default**.
- **Scope:** If enabled in future releases, Firebase (Firestore / Firebase Cloud Messaging) functions purely as a secondary notification or edge sync bridge.
- **Zero Cloud Requirement:** The core application must install, configure, boot, execute, test, and pass all qualification workflows with zero Firebase configuration, zero Firebase SDK credentials, and no external Google Cloud project.
- **Data Flow:** No authoritative customer or lead data originates in or relies upon Firebase. If active, Firebase is updated asynchronously via outbound integration hooks only.

### 2.3 Supabase as Optional Development & Documentation Tooling Only
- **Status:** Tooling and documentation reference only.
- **Zero Hosted Dependency:** NudiSetu has **no dependency** on hosted Supabase cloud infrastructure, Supabase API keys, or Supabase GoTrue authentication.
- **Role:** The installed Supabase integration is retained exclusively for schema best-practice references, SQL query optimization guides, and potential local development inspection tools (e.g., Supabase Studio if locally enabled on high-RAM servers).

---

## 3. Decision Drivers & Rationale

1. **Sovereignty & Compliance:** Financial services customer data, lead parameters, and credit qualification records must remain within the self-hosted perimeter.
2. **Deterministic Offline Execution:** NudiSetu must function in completely air-gapped, on-premises corporate environments where access to Firebase or external cloud endpoints is blocked by firewall policies.
3. **Decoupled Architecture:** Tying the voice engine to proprietary document databases or BaaS platforms creates vendor lock-in. PostgreSQL offers open standards, rich relational integrity, and standard SQL tooling.
4. **Zero Startup Friction:** New developers or local deployments require only a single PostgreSQL instance (via Docker Compose or local installation) with zero cloud setup.

---

## 4. Consequences & Guarantees

- **Guarantees:**
  - Running `pytest` or launching the FastAPI service will never attempt outbound connections to Firebase or Supabase endpoints.
  - If Firebase configuration (`FIREBASE_CONFIG_PATH`) is absent, the application logs `Firebase integration disabled` at startup and continues normal operation without warnings or errors.
  - All database migrations and schema definitions are authored in standard SQL / Alembic for PostgreSQL 16.
- **Trade-offs:**
  - Real-time client updates to the frontend dashboard will utilize native FastAPI WebSockets rather than Firebase Firestore realtime listeners or Supabase Realtime channels.
