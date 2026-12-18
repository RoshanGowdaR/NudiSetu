# NudiSetu — Day 1 Environment Audit & Hardware Assessment

**Audit Date:** 2026-11-23  
**Auditor:** NudiSetu Lead Architect & DevOps Engineer  
**Audit Mode:** Read-Only Non-Destructive Inspection  

---

## 1. Executive Summary

A comprehensive, non-destructive audit of the host environment was performed to establish baseline hardware and runtime capabilities for the NudiSetu platform. NudiSetu is intended to be a low-latency, self-hosted Kannada/English/Kanglish AI voice-agent platform for intelligent loan lead qualification.

The audited workstation meets the primary physical baseline requirements (6 GB VRAM GPU, 16 GB RAM, >100 GB free disk), but presents specific runtime characteristics that dictate our architectural choices:
1. **6 GB VRAM Ceiling:** Constrains local inference. Serving multi-gigabyte LLMs alongside local STT (speech-to-text) and TTS (text-to-speech) simultaneously in GPU memory requires strict model quantisation (e.g., GGUF 4-bit/AWQ) or staged offloading.
2. **High Background RAM Pressure:** The system has 15.23 GB total RAM with ~2.50 GB free at the time of audit. Heavy local builds and unoptimized container deployments risk out-of-memory (OOM) paging.
3. **Storage & OneDrive Integration:** The active workspace resides under `C:\Users\gowda\OneDrive\Desktop\NudiSetu`. A robust `.gitignore` and local Git initialization are mandatory to prevent OneDrive sync locking on build caches, virtual environments, and weights.
4. **CUDA & Docker Runtime:** NVIDIA driver 610.91 with CUDA 13.3 support is installed; standalone CUDA compiler (`nvcc`) is not on PATH. Docker CLI and Docker Compose are installed, though the Docker daemon was not running during the audit.

---

## 2. Environment Audit Findings: Verified Facts vs Supplied Specifications

| Metric / Component | Previously Supplied Specification | Verified Fact (Actual Measurement) | Status | Evidence / Command Source |
| :--- | :--- | :--- | :--- | :--- |
| **Operating System** | Windows 11 | Microsoft Windows [Version 10.0.26300.10075] (Windows 11 Build 26300) | **VERIFIED** | `cmd /c ver`, `platform.platform()` |
| **Shell Environment** | Windows PowerShell | Windows PowerShell 5.1.26100.10068 (Desktop edition); PS 7 (`pwsh`) not installed | **VERIFIED** | `$PSVersionTable.PSVersion` |
| **GPU Model** | NVIDIA RTX 3050 | NVIDIA GeForce RTX 3050 Laptop GPU (Bus-Id `00000000:01:00.0`) | **VERIFIED** | `nvidia-smi` |
| **GPU VRAM** | 6 GB VRAM | 6,144 MiB (6.00 GB) total VRAM; 122 MiB used at idle | **VERIFIED** | `nvidia-smi` |
| **NVIDIA Driver** | Compatible driver | KMD 610.91, Driver-Model WDDM | **VERIFIED** | `nvidia-smi` |
| **CUDA Runtime** | CUDA available | CUDA Driver UMD 13.3 detected; `nvcc` compiler not found on PATH | **PARTIAL** | `nvidia-smi`, `where.exe nvcc` |
| **System RAM** | 16 GB RAM | 15.23 GB visible physical RAM; 2.50 GB free at audit time | **VERIFIED** | `psutil.virtual_memory()` |
| **Disk Storage** | At least 100 GB available | C: Drive Total 475.76 GB; Free: 115.15 GB available | **VERIFIED** | `shutil.disk_usage('.')` |
| **Python Runtimes** | Python available | Python 3.10.11 (Default: `.../Python310/python.exe`), Python 3.14 (Preview: `.../Python314/`) | **VERIFIED** | `where.exe python`, `python --version` |
| **Node.js & npm** | Node.js available | Node.js v24.11.1; npm 11.7.0 | **VERIFIED** | `node -v`, `npm -v` |
| **Version Control** | Git available | git version 2.53.0.windows.1; root `.git` found at `C:\.git` | **VERIFIED (RISK)** | `git --version`, `git rev-parse` |
| **Docker Engine** | Docker & Compose | Docker CLI 29.1.3; Docker Compose v5.0.0-desktop.1; Daemon stopped | **PARTIAL** | `docker --version`, `docker-compose --version` |
| **WSL2** | WSL2 installed | Subsystem pipe restricted in sandbox (`Wsl/E_ACCESSDENIED`) | **PENDING HOST CONFIRMATION** | `wsl -l -q` |
| **Microphone / Audio** | Microphone available | Physical endpoint check blocked by sandbox permissions | **PENDING HOST CONFIRMATION** | AudioEndpoint query |

---

## 3. Hardware Compatibility & Architecture Impact

### 3.1 Preliminary GPU & VRAM Budget (6 GB RTX 3050 Laptop)
- **Constraint:** A 6 GB VRAM ceiling prohibits running unquantized 7B/8B models in FP16 (>14 GB required).
- **Preliminary Estimated Allocation (Subject to Empirical Measurement):**
  - **Local STT Engine:** ~0.8 GB to 1.2 GB VRAM (Faster-Whisper Small/Medium INT8 via CTranslate2).
  - **Local LLM Policy/Extraction Engine:** ~2.5 GB to 3.2 GB VRAM (Qwen 2.5 3B/7B in 4-bit GGUF via llama.cpp).
  - **Local TTS Engine:** ~0.6 GB to 0.9 GB VRAM (Piper TTS / FastSpeech2 ONNX).
  - **CUDA Context & Driver Overhead:** ~0.5 GB.
- **Architectural Protocol:** All model memory allocations are **preliminary engineering estimates** and must not be treated as confirmed benchmarks until measured in isolation. Models must run sequentially or utilize memory-mapped quantized weights (`mmap`) with CPU/GPU hybrid offloading to prevent out-of-memory crashes.

### 3.2 System Memory Dynamics & Component Overhead (16 GB Physical RAM)
- **Point-in-Time Measurement (Audited Evidence):** The physical memory audit measured 15.23 GB total RAM with **~2.50 GB free RAM** at the exact time of inspection. This figure is recorded as verified point-in-time evidence.
- **Dynamic Assessment & Unverified Assumptions:** While background applications were active during the audit, **any potential recovery of 5–8 GB of RAM by closing host applications remains an unverified assumption** until empirically measured under clean boot conditions. Memory management must treat ~2.50 GB as the immediate measured operating headroom.
- **Component Memory Overhead (Estimates Pending Real Measurements):**
  - **PostgreSQL 16:** Estimated at ~60–100 MB RAM for development workloads (pending measurement during container startup).
  - **Docker Desktop Overhead:** The Docker WSL2 / Hyper-V backend (`vmmem`) typically claims substantial host memory if unconfigured. Memory limits via `.wslconfig` are recommended to keep reservation bounded, but exact overhead remains an estimate pending container execution.
  - **FastAPI Core Service:** Estimated at ~50–80 MB RAM for development server.
  - **Local AI Concurrency:** Running concurrent Python processes for STT, LLM, and TTS in system RAM would cause extreme contention. All VRAM allocations (STT ~1.1 GB, LLM ~3.1 GB, TTS ~0.8 GB) and memory figures are **preliminary design estimates pending real benchmarking**. Zero AI models or Docker containers were launched today.

### 3.3 Storage & File System (115 GB Free in OneDrive Path)
- **Observation:** `C:\Users\gowda\OneDrive\Desktop\NudiSetu` is actively monitored by Microsoft OneDrive.
- **Risk:** OneDrive synchronization ignores `.gitignore` and locks active `.venv`, build artifacts, and database files.
- **Recommendation:** Evaluated moving the workspace to `C:\Dev\NudiSetu` (documented in `docs/engineering/WORKSPACE_LOCATION_RECOMMENDATION.md`).

---

## 4. Software Dependencies & Tooling Status

### 4.1 Verified Working & Installed Runtimes
1. **Node.js 24.11.1 & npm 11.7.0:** Verified foundation for the React/Vite/TypeScript frontend dashboard and audio simulator.
2. **Docker CLI 29.1.3 & Docker Compose v5.0.0-desktop.1:** Installed and ready for containerized database services (PostgreSQL) once Docker Desktop service is started.
3. **Python Interpreters Audited:**
   - Python 3.10.11: Installed but **disqualified** due to reaching official End-of-Life (EOL) on October 1, 2026.
   - Python 3.11.7: Installed (`.../Python311/python.exe`), active security maintenance, universal Windows binary wheel support for PyTorch CUDA, CTranslate2, and audio packages.
   - Python 3.14.0: Installed (`.../Python314/python.exe`), verified stable final release (`releaselevel='final'`), but C-extension wheels (CTranslate2, torch CUDA) lag.
   - *Target Decision:* See `docs/engineering/PYTHON_RUNTIME_DECISION.md` (evaluating Python 3.13 candidate with Python 3.11 fallback).

### 4.2 Missing or Inactive Dependencies
1. **CUDA Toolkit Compiler (`nvcc`):** While driver support for CUDA 13.3 exists, the standalone CUDA compiler is not in PATH. Pre-built wheels (PyTorch with bundled CUDA binaries or ONNX Runtime GPU with CUDA 12.x/13.x) should be used instead of building extensions from source.
2. **Docker Daemon:** The Docker Desktop daemon service is not running. Docker commands fail to connect to `//./pipe/docker_engine`. Must be started before initiating containerized databases.
3. **CodeRabbit CLI Standalone Binary:** The Antigravity CodeRabbit plugin is configured, but standalone `coderabbit` CLI executable is not on PATH. Quality reviews can leverage Antigravity's CodeRabbit agent skills and internal review protocols.
4. **Git Repository Isolation:** `C:\.git` is active at the drive root. A local repository (`git init`) must be explicitly scoped to `C:\Users\gowda\OneDrive\Desktop\NudiSetu` to prevent leakage of root filesystem files into tracking.

---

## 5. Strategic Recommendations for Day 2 and Beyond

1. **Python Environment Selection:** Adopt Python 3.13 as candidate or Python 3.11.7 as verified fallback per `PYTHON_RUNTIME_DECISION.md`; do not use EOL Python 3.10.11.
2. **Workspace Migration:** Execute migration to `C:\Dev\NudiSetu` per `WORKSPACE_LOCATION_RECOMMENDATION.md` to eliminate OneDrive file-locking.
3. **Database Architecture:** Deploy Standalone PostgreSQL 16 via Docker Compose per `DATABASE_STRATEGY.md` and ADR-0002.
4. **GPU Inference Engine Selection:** Target `llama.cpp` for local LLM inference, and `faster-whisper` (CTranslate2) or ONNX Runtime for STT/TTS within the 6 GB VRAM budget.
5. **Audio Subsystem Verification:** On Day 2, run a functional microphone and loopback audio test in Python using `sounddevice` to verify hardware capture and playback latency.
