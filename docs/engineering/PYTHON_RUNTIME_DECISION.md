# Python Runtime Evaluation & Decision Record: NudiSetu

**Document Version:** 2.0.0  
**Effective Date:** 2026-11-23  
**Status:** Approved & Implemented (Day 2 Validation Complete)  
**Author:** Lead Software Architect & Systems Engineer  

---

## 1. Executive Summary & Final Selection

On Day 2, comprehensive dependency resolution testing was executed against the candidate runtime **Python 3.14.0** (`C:\Users\gowda\AppData\Local\Programs\Python\Python314\python.exe`).

### Final Decision: Python 3.14.0 Selected & Deployed
- **Status:** **APPROVED & FULLY OPERATIONAL**
- **Virtual Environment:** Initialized at `C:\Dev\NudiSetu\.venv`
- **Pip Version:** `26.3`
- **Resolution Result:** 100% successful resolution and installation of all core backend runtime and development packages with zero compilation errors and 100% pre-compiled Windows binary wheels.

---

## 2. Dry-Run Dependency Resolution Evidence

An initial dry-run resolution test (`pip install --dry-run`) was performed on the host Python 3.14 interpreter:
- `fastapi` (0.165.0) — Pure Python / Starlette
- `uvicorn` (0.54.0) — Pre-compiled wheels
- `pydantic-settings` (2.16.3) — Pure Python
- `pydantic-core` (2.50.5) — Pre-built wheel: `pydantic_core-2.50.5-cp314-cp314-win_amd64.whl`
- `sqlalchemy` (2.1.9) — Pre-built wheel: `sqlalchemy-2.1.9-cp314-cp314-win_amd64.whl`
- `greenlet` (3.5.6) — Pre-built wheel: `greenlet-3.5.6-cp314-cp314-win_amd64.whl`
- `asyncpg` (0.32.0) — Pre-built wheel: `asyncpg-0.32.0-cp314-cp314-win_amd64.whl`
- `alembic` (1.20.1) — Pure Python
- `pytest` (9.2.0) & `pytest-asyncio` (1.5.0) — Pure Python
- `httpx` (0.28.1) — Pure Python

No C++ build tools or MSVC compilers were required during installation.

---

## 3. Host Interpreter Comparison Summary

| Interpreter | Version | Host Status | Day 2 Status | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `Python 3.10` | 3.10.11 | Installed | Disqualified | Reached official EOL on October 1, 2026. |
| `Python 3.11` | 3.11.7 | Installed | Maintained as Fallback | Retained as emergency fallback in case future AI frameworks require it. |
| `Python 3.13` | N/A | Not Installed | Not Needed | Python 3.14 resolved cleanly without requiring Python 3.13 installation. |
| **Python 3.14** | **3.14.0** | **Installed** | **SELECTED & ACTIVE** | **Primary runtime for NudiSetu `.venv`.** |

---

## 4. Operational Instructions

To activate the verified Python 3.14 environment:
```powershell
# In PowerShell:
.\.venv\Scripts\Activate.ps1

# Verify version:
python --version
# Expected: Python 3.14.0
```
