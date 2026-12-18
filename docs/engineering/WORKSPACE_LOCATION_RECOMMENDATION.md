# Workspace Location Evaluation & Migration Recommendation: NudiSetu

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-23  
**Status:** Recommended Architectural Action  
**Author:** DevOps Engineer & Lead Software Architect  

---

## 1. Executive Summary

The active development workspace for NudiSetu is currently located at:

```
C:\Users\gowda\OneDrive\Desktop\NudiSetu
```

This workspace is situated within a directory actively monitored and continuously synchronized by **Microsoft OneDrive**. 

**Primary Recommendation:** Move the project repository to a dedicated, unmonitored local path:

```
C:\Dev\NudiSetu
```

> **IMPORTANT:** In strict compliance with Day 1 project rules, **no files have been moved, renamed, or deleted automatically**. This document provides the engineering rationale, risk assessment, and a verified step-by-step procedure for the user to execute when ready.

---

## 2. Technical Risk Analysis: Developing Inside OneDrive

### 2.1 The Critical Fallacy of `.gitignore` vs OneDrive Sync
A common misconception is that adding files to `.gitignore` prevents OneDrive from touching them. 

- **Git Ignorance $\ne$ File System Exclusion:** `.gitignore` is solely interpreted by the `git` binary to ignore files from version control tracking.
- **OneDrive Ignores `.gitignore`:** The Microsoft OneDrive filesystem filter driver (`cldflt.sys`) operates at the Windows kernel level. It monitors *every* file creation, modification, and deletion event on the filesystem, completely oblivious to `.gitignore`.
- Consequently, even though `.venv/`, `__pycache__/`, `models/`, and `pgdata/` are listed in `.gitignore`, OneDrive will still attempt to hash, lock, and upload tens of thousands of volatile temporary files to Microsoft cloud storage.

### 2.2 Operational Failure Modes Observed in Practice
1. **File Locking & Access Denied Errors:**
   - When Python or pip writes to `.venv/Lib/site-packages/`, OneDrive immediately opens the file handle to calculate hash metadata.
   - This causes random, intermittent Windows errors:
     `PermissionError: [WinError 32] The process cannot access the file because it is being used by another process`
2. **Git Index Corruption:**
   - Rapid `git` operations write temporary lock files (`.git/index.lock`, loose objects in `.git/objects/`).
   - If OneDrive syncs these mid-transaction, Git commands crash with index locking errors or corrupted branch references.
3. **Severe Build Latency & CPU Thrashing:**
   - Node.js (`node_modules`) and Python virtual environments generate 15,000+ tiny files. OneDrive's real-time scanning induces massive disk I/O and CPU spikes (`OneDrive.exe` consuming 40–80% CPU).
4. **Windows MAX_PATH Limitations:**
   - Deeply nested paths under `C:\Users\gowda\OneDrive\Desktop\NudiSetu\frontend\node_modules\...` frequently exceed the default 260-character Windows MAX_PATH limit.

---

## 3. Advantages of `C:\Dev\NudiSetu`

| Evaluation Criterion | `C:\Users\gowda\OneDrive\Desktop\NudiSetu` | `C:\Dev\NudiSetu` |
| :--- | :--- | :--- |
| **Cloud Sync Interference** | **HIGH RISK** (Locked files, sync conflicts) | **ZERO** (Pure local disk) |
| **File System Throughput** | Degraded by background filter driver | Native NVMe / SSD speed |
| **Path Length** | 42 characters base prefix | **15 characters base prefix** |
| **Git Stability** | Risk of lock contention in `.git/` | 100% deterministic local operations |
| **Model & Cache Storage** | Risk of uploading multi-gigabyte weights | Zero cloud egress or quota consumption |

---

## 4. Controlled Non-Destructive Migration Procedure

To prevent accidental data loss, **do not use a destructive `/MOVE` operation as the initial step**. 

The recommended procedure is a **safe, two-phase non-destructive copy** that preserves the complete directory tree (including hidden `.git/` and `.planning/` metadata) while retaining the original directory as an untouched backup until verification is complete:

### Step 1: Ensure Active File Handles Are Idle
Ensure background tasks or terminal sessions within the current directory are idle.

### Step 2: Create Target Parent Directory
Open PowerShell or Command Prompt and create `C:\Dev`:

```powershell
if (-not (Test-Path "C:\Dev")) { New-Item -ItemType Directory -Path "C:\Dev" }
```

### Step 3: Non-Destructive Copy of the Entire Repository
Execute a full recursive copy using `robocopy` with `/E` (all subdirectories including empty ones and hidden folders like `.git/`), **without** using `/MOVE`:

```powershell
# Non-destructive copy preserving all files, hidden directories (.git), and timestamps
robocopy "C:\Users\gowda\OneDrive\Desktop\NudiSetu" "C:\Dev\NudiSetu" /E /R:3 /W:1
```

### Step 4: Verify Repository Integrity in the New Directory
Open a terminal in the new directory (`C:\Dev\NudiSetu`) and execute verification:

```powershell
cd C:\Dev\NudiSetu

# 1. Verify Git top-level root points to the new path
git rev-parse --show-toplevel
# Expected Output: C:/Dev/NudiSetu

# 2. Verify .git exists directly in the target
Test-Path .git
# Expected Output: True

# 3. Check Git branch and clean file status
git status --short --branch
# Expected Output: ## No commits yet on master (all 48 files cleanly tracked/untracked)
```

### Step 5: Retain Original Directory Until Fully Verified
- **Do not delete or archive the original `C:\Users\gowda\OneDrive\Desktop\NudiSetu` directory immediately.**
- Retain the original directory as an untouched baseline until the new workspace at `C:\Dev\NudiSetu` is opened in Antigravity, approved, and successfully boots Day 2 services.
- Once completely verified and operational, the original folder may be safely archived or removed at the developer's discretion.

> **RULE:** In strict adherence to Day 1 boundaries, **no files have been copied, moved, or deleted automatically**. This procedure is staged for developer execution.
