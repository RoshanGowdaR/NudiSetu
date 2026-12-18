# Day 2 Automated Test & Live Acceptance Report

**Project:** NudiSetu  
**Date:** 2026-11-23  
**Test Framework:** Pytest 9.2.0 (`pytest-asyncio` 1.5.0, `httpx` 0.28.1)  
**Python Runtime:** Python 3.14.0 (Windows 11 AMD64)  
**Environment:** Isolated Virtual Environment (`.venv`)  
**Database:** PostgreSQL 16 Alpine (`nudisetu_postgres` on `127.0.0.1:5432`, Healthy)  
**Web Server:** Uvicorn 0.54.0 on `http://127.0.0.1:8000` (PID 32576)  

---

## 1. Summary Results

| Metric | Count | Percentage |
| :--- | :--- | :--- |
| **Total Tests Collected** | **18** | 100% |
| **Passed Tests** | **18** | **100.0%** |
| **Skipped Tests** | **0** | 0.0% |
| **Failed Tests** | **0** | 0.0% |
| **Warnings** | **0** | 0.0% |
| **Full Suite Execution Duration** | **1.36s** | — |
| **Consecutive Integration Runs (3x)** | **3 / 3 Passed** | **100.0%** |
| **Live HTTP API Status** | **Operational** | `/health/live` (200), `/health/ready` (200) |

---

## 2. Repeated Integration Test Execution (3 Consecutive Passes)

To guarantee that the module-scoped event loop and engine disposal lifecycle completely eliminated transient cross-loop connection pool errors, the integration test suite was executed three consecutive times against the live PostgreSQL 16 container:

```powershell
& ".\.venv\Scripts\pytest" -v tests/integration/test_postgres_integration.py
```

### Run Results
- **Run 1:** 2 passed in 0.89s
- **Run 2:** 2 passed in 0.95s
- **Run 3:** 2 passed in 0.90s

All three runs passed with zero failures, zero warnings, and zero skipped tests.

---

## 3. Live FastAPI HTTP Verification (Actual Process)

The actual FastAPI service was launched via Uvicorn in background daemon mode:
```powershell
& ".\.venv\Scripts\python.exe" -m uvicorn nudisetu.main:app --host 127.0.0.1 --port 8000
```

### Server Startup Output
```
INFO:     Started server process [32576]
INFO:     Waiting for application startup.
2026-11-23 14:14:51,493 [INFO] [nudisetu] NudiSetu starting up (env=development, host=127.0.0.1, port=8000)
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

### Live HTTP Endpoint Requests

#### 1. `GET http://127.0.0.1:8000/health/live`
- **Request:** `Invoke-WebRequest -Uri "http://127.0.0.1:8000/health/live"`
- **HTTP Status Code:** `200 OK`
- **Response Payload:**
  ```json
  {
    "status": "alive",
    "service": "nudisetu",
    "version": "0.1.0"
  }
  ```

#### 2. `GET http://127.0.0.1:8000/health/ready`
- **Request:** `Invoke-WebRequest -Uri "http://127.0.0.1:8000/health/ready"`
- **HTTP Status Code:** `200 OK`
- **Server Log:**
  ```
  2026-11-23 14:15:03,860 [INFO] [nudisetu.storage.database] Initialized async database engine (host=127.0.0.1, port=5432, db=nudisetu_db, pool_size=5)
  INFO: 127.0.0.1:55766 - "GET /health/ready HTTP/1.1" 200 OK
  ```
- **Response Payload:**
  ```json
  {
    "status": "ready",
    "database": "connected"
  }
  ```
- **Verification Guarantee:** Demonstrates unmocked, live TCP socket connection to PostgreSQL 16 container, successful execution of `SELECT 1`, and zero credential or secret leakage in response bodies.

---

## 4. Full Test Inventory (18 Passed)

### A. Real Integration Tests (`tests/integration/test_postgres_integration.py`)
- `test_real_postgres_connection_and_ping`: **PASSED**  
  *Verifies live socket connection to PostgreSQL 16 via application's `get_engine()`, queries `SELECT version()`, and asserts server identifies as PostgreSQL.*
- `test_real_postgres_session_query`: **PASSED**  
  *Verifies real transaction query using `get_sessionmaker()`, executes `SELECT 1 + 1 AS sum`, validates scalar result equals 2, and verifies clean session/transaction closure.*

### B. Unit Tests (16 Passed)
- `test_app_import` (`tests/unit/test_app_import.py`): **PASSED**
- `test_storage_package_import` (`tests/unit/test_app_import.py`): **PASSED**
- `test_config_package_import` (`tests/unit/test_app_import.py`): **PASSED**
- `test_settings_default_values` (`tests/unit/test_config.py`): **PASSED**
- `test_settings_rejects_non_localhost_binding` (`tests/unit/test_config.py`): **PASSED**
- `test_settings_rejects_invalid_port` (`tests/unit/test_config.py`): **PASSED**
- `test_settings_rejects_invalid_pool_size` (`tests/unit/test_config.py`): **PASSED**
- `test_safe_database_url_creation` (`tests/unit/test_config.py`): **PASSED**
- `test_credentials_not_exposed_in_repr` (`tests/unit/test_config.py`): **PASSED**
- `test_health_live_endpoint_succeeds_without_database` (`tests/unit/test_health_endpoints.py`): **PASSED**
- `test_health_ready_endpoint_failure_when_database_unavailable` (`tests/unit/test_health_endpoints.py`): **PASSED**
- `test_health_ready_endpoint_success_when_database_available` (`tests/unit/test_health_endpoints.py`): **PASSED**
- `test_health_endpoints_do_not_leak_credentials` (`tests/unit/test_health_endpoints.py`): **PASSED**
- `test_session_lifecycle_success` (`tests/unit/test_session_lifecycle.py`): **PASSED**
- `test_session_lifecycle_rollback_on_exception` (`tests/unit/test_session_lifecycle.py`): **PASSED**
- `test_close_engine_disposal` (`tests/unit/test_session_lifecycle.py`): **PASSED**

---

## 5. PostgreSQL Container & Storage Verification

```powershell
docker compose ps
docker volume ls --filter name=postgres_data
```
- **Container Name:** `nudisetu_postgres`
- **Image:** `postgres:16-alpine`
- **Status:** `Up 18 minutes (healthy)`
- **Port:** `127.0.0.1:5432->5432/tcp`
- **Volume:** `nudisetu_postgres_data` (`local` driver, persistent and preserved)
- **Database Schema:** Baseline Alembic migration `3b93178776a8_baseline_foundation` applied and active.
