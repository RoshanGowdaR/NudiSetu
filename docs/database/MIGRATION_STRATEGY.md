# Database Migration Strategy & Lifecycle: NudiSetu

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-23  
**Status:** Approved Architectural Baseline  

---

## 1. Migration Framework & Tooling

NudiSetu uses **Alembic** alongside **SQLAlchemy 2.0** as its authoritative, version-controlled database migration framework.

### Core Principles
1. **Version Controlled Evolution:** No schema changes are executed via raw manual SQL commands in production or shared environments. All alterations must be recorded in Alembic revision scripts.
2. **Deterministic Forward & Backward Steps:** Every migration script must define both `upgrade()` and `downgrade()` methods to guarantee clean rollback capabilities.
3. **Zero Runtime Auto-Migration:** The FastAPI application does **not** call `alembic upgrade head` or `metadata.create_all()` automatically on application startup. Migrations must be executed explicitly via CLI or deployment scripts by an administrative role (`nudisetu_migrator`).

---

## 2. Directory Layout & Organization

Migrations reside inside the `storage` module within application source:

```
src/nudisetu/storage/
├── __init__.py
├── connection.py               # Async engine & sessionmaker definitions
├── models/                     # SQLAlchemy declarative model definitions
│   ├── __init__.py
│   ├── lead.py
│   ├── session.py
│   ├── transcript.py
│   └── qualification.py
└── migrations/                 # Alembic root
    ├── alembic.ini             # Alembic configuration template
    ├── env.py                  # Environment loader referencing Base.metadata
    ├── script.py.mako          # Revision generator template
    └── versions/               # Sequential migration scripts
        ├── 0001_initial_schema.py
        └── ...
```

---

## 3. Migration Workflow & CLI Standards

### 3.1 Generating a New Migration
When SQLAlchemy declarative models are updated:

```bash
# 1. Set migration target URL to local database
export DATABASE_URL="postgresql+asyncpg://nudisetu_migrator:secret@localhost:5432/nudisetu_db"

# 2. Generate revision script with autogenerate detection
alembic revision --autogenerate -m "add_business_vintage_index"

# 3. Inspect generated script in migrations/versions/ to verify safety:
#    - Verify non-destructive index creation (CONCURRENTLY where applicable)
#    - Verify column additions provide safe default values or allow NULL
```

### 3.2 Applying Migrations
```bash
# Upgrade database schema to the latest revision
alembic upgrade head

# Downgrade schema by one revision (if rollback required)
alembic downgrade -1
```

---

## 4. Safety Guardrails for Zero-Downtime Schema Changes

1. **Adding Non-Nullable Columns:** Columns added to populated tables must be added as `NULL` first, backfilled with default values in batches, and then set to `NOT NULL` in a subsequent migration.
2. **Index Creation:** Indexes on high-volume tables (e.g. `transcripts`) must be created with `CONCURRENTLY` (or equivalent lock-free strategies) in production to avoid table write locks.
3. **Table Renaming / Dropping:** Deprecated columns or tables must go through a deprecation cycle:
   - *Phase 1:* Mark column as deprecated; application stops writing to it.
   - *Phase 2:* Stop reading from column.
   - *Phase 3:* Drop column in a scheduled maintenance migration.
