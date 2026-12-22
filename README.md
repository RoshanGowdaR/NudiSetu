# NudiSetu (ನುಡಿಸೇತು)

> **Self-Hosted Multilingual AI Voice-Agent Platform for Intelligent Loan Lead Qualification**

[![Status](https://img.shields.io/badge/Status-Day%207%20STT%20Benchmarking%20(Partial%20%2F%20In%20Review)-yellow)]()
[![License](https://img.shields.io/badge/License-Proprietary-blue)]()
[![Hardware](https://img.shields.io/badge/Hardware-NVIDIA%20RTX%203050%20(6GB)-orange)]()
[![Python](https://img.shields.io/badge/Python-3.14.0-blue)]()
[![Database](https://img.shields.io/badge/Database-PostgreSQL%2016-blue)]()
[![Tests](https://img.shields.io/badge/Tests-164%20Python%20%2B%2033%20Frontend%20passed-brightgreen)]()

---

## 1. Overview & Vision

**NudiSetu** (ನುಡಿಸೇತು — Bridge between Languages and Conversations) is an enterprise-grade, self-hosted AI voice-agent platform designed to automate loan lead qualification and customer conversational interactions in **Kannada**, **Indian English**, and **Kanglish** (Kannada-English code-switching).

### Primary Objective
Deliver a natural, intelligent, low-latency voice qualification experience that communicates fluently with loan applicants, extracts structured financial parameters, evaluates preliminary eligibility using deterministic business rules, generates document checklists, and coordinates seamless transfers to human loan officers.

### Supported Products
1. **Personal Loans:** Salaried applicant screening, FOIR ceiling checks, debt capacity assessment.
2. **Business Loans:** Self-employed traders and MSMEs, registration vintage validation, average daily bank balance screening.
3. **Home Loans / Mortgage:** Purchase and construction financing, indicative LTV benchmark guidance, comprehensive property title document checklists (E-Khata, Mother Deed, EC 2004–present).

---

## 2. Core Architectural Axiom: "CODE DECIDES. LLM SPEAKS."

The foundational engineering rule of NudiSetu is:

> **CODE DECIDES. LLM SPEAKS.**

- **Deterministic Code Ownership:** Questionnaire progression, state management, FOIR/LTV calculations, preliminary screening decisions, and callback scheduling are executed purely by deterministic Python code.
- **LLM Function:** The Large Language Model (LLM) functions strictly as a natural language interface: understanding vernacular Kannada, handling conversational repairs and negations, and formulating polite responses.
- **Strict Guardrails:** The LLM is strictly prohibited from computing eligibility, overriding policies, or promising loan approvals. Output text is intercepted and validated by an **Output Response Guard** before speech synthesis.

---

## 3. Quick Start & Local Development (Day 2 Baseline)

### Prerequisites
- Windows 11 with Python 3.14.0 (64-bit AMD64)
- Docker Desktop (with Linux container engine)
- Workstation physical RAM: at least 4.0 GB free before starting Docker

### Setup Virtual Environment & Dependencies
```powershell
# Create isolated virtual environment
python -m venv .venv

# Upgrade pip inside .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip

# Install project and development dependencies in editable mode
.\.venv\Scripts\pip install -e ".[dev]"
```

### Configure Local Database
```powershell
# Start local PostgreSQL 16 container (ensure >=4 GB RAM is free)
docker compose up -d postgres

# Run baseline database migrations
.\.venv\Scripts\alembic upgrade head
```

### Start Development Server
```powershell
# Bind to localhost (127.0.0.1:8000)
.\.venv\Scripts\uvicorn nudisetu.main:app --host 127.0.0.1 --port 8000 --reload
```

### Verify Service Health
- **Process Liveness:** `http://127.0.0.1:8000/health/live`
- **Database Readiness:** `http://127.0.0.1:8000/health/ready`

### Run Automated Tests
```powershell
# Backend suite (123 unit + 41 real PostgreSQL & WebSocket/VAD integration tests)
.\.venv\Scripts\python.exe -m pytest -v
# Output: 164 passed, 1 warning in ~5.3s

# Frontend Voice Simulator unit tests & TypeScript build
cd frontend
npm test
npm run build
```

### Run Browser Voice Simulator (Day 5)
```powershell
# Terminal 1: Start FastAPI audio gateway (localhost-only)
.\.venv\Scripts\python.exe -m uvicorn nudisetu.main:app --host 127.0.0.1 --port 8000

# Terminal 2: Start Vite simulator UI (localhost-only)
cd frontend
npm run dev
# Open http://127.0.0.1:5173/
```

---

## 4. Repository Structure

```
NudiSetu/
├── .planning/                  # GSD planning artifacts & project memory
│   ├── config.json             # GSD workflow configuration
│   ├── PROJECT.md              # Vision, boundaries, and hardware specifications
│   ├── REQUIREMENTS.md         # Functional (PRD) & non-functional requirements
│   ├── ROADMAP.md              # Milestone-oriented phase progression
│   ├── STATE.md                # Real-time project memory & active milestone
│   └── research/               # Technical spikes & latency budget analysis
├── alembic/                    # Database schema migration scripts
│   ├── versions/               # Migration revision history
│   └── env.py                  # Alembic runtime configuration
├── configs/                    # Application configuration & lending policy JSONs
├── docs/                       # Comprehensive engineering documentation
│   ├── architecture/           # System design, data flow, and ADRs
│   ├── database/               # Database setup, strategy, security, and models
│   ├── engineering/            # Environment audits, implementation, test reports
│   └── requirements/           # Product scope, business rules, acceptance criteria
├── scripts/                    # Automation and diagnostic utility scripts
├── src/                        # Core Python application source
│   └── nudisetu/
│       ├── main.py             # FastAPI application entrypoint & health probes
│       ├── config.py           # Centralized settings & safe URL constructor
│       ├── audio/              # Streaming gateway, VAD, and resampling
│       ├── stt/                # Multilingual speech-to-text & entity normalizer
│       ├── conversation/       # Dialogue state machine & response guard
│       ├── policy/             # Deterministic loan qualification engine
│       ├── llm/                # Local LLM dialogue manager
│       ├── tts/                # Neural speech synthesis & stream flusher
│       ├── telephony/          # SIP/PSTN trunking adapters (Future)
│       ├── storage/            # PostgreSQL persistence & async session manager
│       └── crm/                # Lead distribution & WhatsApp checklist dispatch
├── tests/                      # Automated test suite
│   ├── unit/                   # Unit tests (Import, config, health, session)
│   ├── integration/            # Live PostgreSQL integration tests
│   └── e2e/                    # End-to-end voice simulation tests
├── frontend/                   # React/Vite/TypeScript operations dashboard & audio simulator
├── data/                       # Synthetic test fixtures (Customer PII strictly excluded)
├── models/                     # Local model weights cache (Git-ignored)
├── artifacts/                  # Generated test and build artifacts
├── docker-compose.yml          # Local PostgreSQL 16 container definition
├── pyproject.toml              # Modern Python packaging configuration (PEP 621)
├── alembic.ini                 # Alembic migration configuration
├── .editorconfig               # Universal coding style configuration
├── .env.example                # Configuration environment variable template
└── .gitignore                  # Git exclusions for secrets, venvs, and model weights
```
