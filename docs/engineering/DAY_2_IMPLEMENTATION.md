# Day 2 Implementation Report: Backend & PostgreSQL Foundation

**Project:** NudiSetu  
**Date:** 2026-11-23  
**Status:** Day 2 Final Acceptance Complete — Operational Backend & Live PostgreSQL Verified (18/18 Tests Passed)  

---

## 1. Executive Summary

On Day 2, the core backend foundation and local database infrastructure for NudiSetu were created, integrated, and verified live:
1. **Python Runtime:** Validated system Python 3.14.0 (64-bit AMD64, Windows 11). Verified binary wheel resolution for all core packages (`asyncpg`, `sqlalchemy`, `greenlet`, `pydantic-core`).
2. **Isolated Virtual Environment:** Created `.venv` inside `C:\Dev\NudiSetu\.venv`, upgraded pip to 26.3, and defined packaging standards in `pyproject.toml`.
3. **Database Architecture:** Configured PostgreSQL 16 Alpine via `docker-compose.yml` bound strictly to `127.0.0.1:5432` with a named persistent volume (`postgres_data`), low memory constraints (`256M` reservation / `512M` limit), and secure credentials generated in `.env` (git-ignored).
4. **Database Access Layer:** Built an asynchronous engine and session manager (`src/nudisetu/storage/database.py`) using SQLAlchemy 2.x and `asyncpg`, with safe URL creation (`URL.create`), connection pooling, graceful disposal, and a credential-safe `SELECT 1` health ping.
5. **Alembic Migrations:** Initialized Alembic with async template, wired `alembic/env.py` to use `nudisetu.config` settings dynamically and bind to `Base.metadata`, and applied the initial `baseline_foundation` migration.
6. **FastAPI Application:** Implemented `src/nudisetu/main.py` with structured logging, clean lifespan resource cleanup, `GET /health/live` (zero DB dependency), and `GET /health/ready` (database-aware, 503 on disconnection, zero credential leakage).
7. **Automated Testing & Lifecycle Fix:** Resolved an asynchronous engine lifecycle issue in pytest-asyncio by introducing a module-scoped event loop fixture. All 18 tests (16 unit, 2 real PostgreSQL integration tests) pass with 100% success across 3 consecutive runs.
8. **Live API Acceptance:** Ran Uvicorn on `127.0.0.1:8000` as a live process; verified `GET /health/live` returns HTTP 200 and `GET /health/ready` confirms live PostgreSQL connectivity over HTTP.

---

## 2. Python Runtime & Environment

### Selected Interpreter
- **Interpreter Path:** `C:\Users\gowda\AppData\Local\Programs\Python\Python314\python.exe`
- **Version:** Python 3.14.0 (`tags/v3.14.0:ebf955d`, 64-bit AMD64)
- **Host OS:** Windows 11 (Build 10.0.26300)
- **Virtual Environment Path:** `C:\Dev\NudiSetu\.venv`
- **Virtual Environment Pip Version:** 26.3

### Dependency Matrix (`pyproject.toml`)
| Package | Installed Version | Purpose |
| :--- | :--- | :--- |
| `fastapi` | `0.165.0` | Asynchronous Web API Framework |
| `uvicorn` | `0.54.0` | ASGI Web Server |
| `pydantic-settings` | `2.16.3` | Typed Configuration Loading and Validation |
| `pydantic` | `2.14.4` | Data Validation and Schema Definitions |
| `sqlalchemy` | `2.1.9` | Asynchronous SQL Toolkit and ORM |
| `greenlet` | `3.5.6` | SQLAlchemy Asyncio Concurrency Engine |
| `asyncpg` | `0.32.0` | Asynchronous PostgreSQL Driver |
| `alembic` | `1.20.1` | Database Schema Migrations |
| `python-dotenv` | `1.2.4` | Environment Variable Loading from `.env` |
| `pytest` | `9.2.0` | Test Runner (Dev) |
| `pytest-asyncio` | `1.5.0` | Async Test Extension (Dev) |
| `httpx` | `0.28.1` | Async HTTP Client for API Testing (Dev) |

---

## 3. Database Architecture & Container Configuration

### PostgreSQL 16 Specifications
- **Image:** `postgres:16-alpine` (minimal resource footprint)
- **Container Name:** `nudisetu_postgres`
- **Host Binding:** Strictly `127.0.0.1:5432` (never exposed to external interfaces or local network)
- **Volume:** `postgres_data` (named persistent Docker volume, verified present)
- **Memory Limits:** `512M` hard limit, `256M` reservation
- **Postgres Tuning Flags:**
  - `shared_buffers=128MB`
  - `max_connections=50`
  - `work_mem=4MB`
- **Healthcheck:** `pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB} -h 127.0.0.1`
- **Runtime Status:** `Up (healthy)`

### Credential Governance
- Credentials generated via `secrets.token_urlsafe(24)` and written directly to `.env`.
- `.env` verified as untracked in Git (`git check-ignore .env`).
- `.env.example` committed with placeholders only.
- Raw passwords stored as `pydantic.SecretStr` in application memory to prevent accidental logging or exposure in exception messages.
- Database connection strings constructed using `sqlalchemy.engine.URL.create()` to avoid manual string interpolation and escaping bugs.

---

## 4. API Endpoints & Live Verification

### 1. `GET /health/live`
- **Purpose:** Process liveness probe.
- **Dependency:** None (does not query database or network services).
- **Live Response Code:** `200 OK`
- **Live Payload:**
  ```json
  {
    "status": "alive",
    "service": "nudisetu",
    "version": "0.1.0"
  }
  ```

### 2. `GET /health/ready`
- **Purpose:** Database connectivity readiness probe.
- **Dependency:** Executes `SELECT 1` via `nudisetu.storage.database.check_database_health()`.
- **Live Response Code:** `200 OK`
- **Live Payload:**
  ```json
  {
    "status": "ready",
    "database": "connected"
  }
  ```
- **Security Guarantee:** Error messages and responses sanitize all connection strings and credentials.

---

## 5. Async Engine Lifecycle Diagnosis & Fix

### Problem
When executing PostgreSQL integration tests with pytest-asyncio:
- Test 1 (`test_real_postgres_connection_and_ping`) passed.
- Test 2 (`test_real_postgres_session_query`) skipped because `check_database_health()` returned `False`.

### Diagnosis
1. Under default pytest-asyncio settings, each async test ran inside a newly created function-scoped event loop.
2. The application uses a global singleton `AsyncEngine` (`_engine`). Test 1 initialized `_engine` and opened an asyncpg connection on loop 1.
3. When test 1 ended, loop 1 was closed. When test 2 started on loop 2, the global connection pool still held connections bound to loop 1.
4. Calling `check_database_health()` raised an `AttributeError`/`RuntimeError` on closed loop transport internals.
5. `check_database_health()` caught `Exception` generically and returned `False`, masking the event loop defect.

### Solution
1. **Module-Scoped Event Loop:** Defined `@pytest_asyncio.fixture(scope="module", loop_scope="module", autouse=True)` in `tests/integration/test_postgres_integration.py` so both tests share the same event loop.
2. **Deterministic Cleanup:** The fixture disposes the engine before tests begin and in a `finally` block on module completion, ensuring no connection pool leakage.
3. **Selective Exception Handling in `check_database_health()`:** Restricted caught exceptions to `(SQLAlchemyError, OSError)` for genuine connectivity drops. Unexpected system/lifecycle exceptions are logged with full stack trace and re-raised.
4. **Direct AsyncSession Verification:** Refactored `test_real_postgres_session_query` to acquire an `AsyncSession` from `get_sessionmaker()`, execute `SELECT 1 + 1 AS sum`, assert scalar result `2`, and verify `assert not session.in_transaction()`.
5. **Repeated Validation:** Ran 3 consecutive integration test executions (all passed: 2/2 each, ~0.9s duration).

---

## 6. How to Run the Application Locally

### Starting the Database Container
```powershell
docker compose up -d postgres
```

### Checking Container Health
```powershell
docker compose ps
```

### Running Alembic Migrations
```powershell
.\.venv\Scripts\alembic upgrade head
```

### Starting the FastAPI Server
```powershell
.\.venv\Scripts\python.exe -m uvicorn nudisetu.main:app --host 127.0.0.1 --port 8000
```

### Running Automated Tests
```powershell
# Run full suite (18 tests: 16 unit, 2 integration)
.\.venv\Scripts\pytest -v

# Run integration tests only
.\.venv\Scripts\pytest -v tests/integration/test_postgres_integration.py
```
