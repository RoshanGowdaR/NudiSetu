# NudiSetu Git Branching and Release Workflow

**Effective Date:** 2026-12-18  
**Authoritative Local Workspace:** `C:\Dev\NudiSetu`  
**Official Private GitHub Repository:** `https://github.com/RoshanGowdaR/NudiSetu.git` (`origin`)  
**Repository Local Git Identity:** `RoshanGowdaR` (`gowdaroshan49@gmail.com`)

---

## 1. Branch Architecture

NudiSetu enforces a strict three-tier branch model:

1. **`main` (Default Branch):**
   - Holds the stable, reviewed, production-ready project baseline.
   - Receives changes **only** via pull requests from `developer`.
   - Direct feature pushes to `main` are prohibited.
2. **`developer` (Integration Branch):**
   - Receives reviewed milestone feature branches via pull requests.
   - Holds integration-ready milestones before promotion to `main`.
   - Direct implementation pushes to `developer` are prohibited.
3. **`feature/<milestone-name>` (Active Development Branches):**
   - All milestone development, commits, and pushes happen exclusively on a dedicated feature branch.
   - Initial baseline branch: `feature/day-06-baseline` (tagged `day-06-baseline`).
   - Subsequent examples: `feature/day-07-multilingual-stt`, `feature/day-08-local-llm-rag`, `feature/day-09-local-tts`.

---

## 2. Mandatory Milestone Workflow (Day 7 Onward)

**Standard Operating Flow:**  
`Develop -> Test -> Commit -> Push Feature Branch -> Manual PR (feature -> developer) -> Manual PR (developer -> main)`

1. **Create Feature Branch from Latest `origin/developer`:**
   ```powershell
   git fetch origin
   git switch -c feature/day-07-multilingual-stt origin/developer
   ```
   Never branch from stale `main` or an outdated feature branch.
2. **Implement & Validate:**
   - Run full backend tests (`.\.venv\Scripts\python.exe -m pytest -v`), frontend tests (`npm test`), production build (`npm run build`), integration checks, and security/privacy audit.
3. **Commit with Clear Milestone Prefix:**
   - Examples: `feat(day-07): integrate multilingual local STT`, `feat(day-08): add local conversational intelligence`.
   - Never commit incomplete milestone work as completed.
4. **Push ONLY the Active Feature Branch:**
   ```powershell
   git push -u origin feature/day-07-multilingual-stt
   ```
5. **Manual Pull Requests (User-Controlled):**
   - User manually opens and merges `feature/<milestone>` → `developer`.
   - User manually opens and merges `developer` → `main`.
   - Automated tools must **never** create or merge PRs automatically or push directly to `developer` or `main`.

---

## 3. Tags & Rollback Policy

- **Baseline Tag:** Annotated tag `day-06-baseline` marks the initial verified Day 6 repository baseline (`chore: establish NudiSetu baseline through Day 6`).
- **Safe Rollback:** If a merged feature introduces a defect:
  1. Identify the offending commit hash.
  2. Create a revert commit (`git revert <commit-hash>`) on a new/appropriate feature branch.
  3. Re-run full regression tests.
  4. Push the feature branch and merge through the standard PR flow.
- **No History Rewrites:** Never force-push (`git push --force`) or rewrite shared remote history on `main`, `developer`, or shared branches.

---

## 4. Recommended GitHub Branch Protection Settings

Configure via GitHub repository **Settings → Branches** (user-controlled):

- Protect `main`: require pull request before merging; block direct pushes and force pushes.
- Protect `developer`: require pull request before merging (enforcing feature-only integration); block direct pushes and force pushes.
- Require status checks to pass before merging where CI workflows are enabled.

---

## 5. Secret & Artifact Exclusion Rules

Never stage or commit:
- `.env` (commit `.env.example` with placeholders only)
- Virtual environments (`.venv/`, `venv/`, `shruti_venv/`) or `node_modules/`
- Model weights or binaries (`models/*` except `models/.gitkeep`, `*.cact`, `*.gguf`, `*.onnx`, `*.safetensors`, `*.bin`, `*.pt`, `*.pth`)
- Audio files or recordings (`*.wav`, `*.mp3`, `*.pcm`, `*.raw`, `*.ogg`, `*.m4a`, `*.flac`, `*.aac`, `recordings/`, `audio_samples/`)
- Customer PII, transcripts, or database dumps (`*.db`, `*.sqlite*`, `data/*` except `data/.gitkeep` and synthetic fixtures)
- Build/IDE caches (`__pycache__/`, `frontend/dist/`, `*.tsbuildinfo`, `.pytest_cache/`)
- Never embed PATs, passwords, or tokens in remote URLs, commit messages, or docs. Authenticate exclusively via Git Credential Manager or authenticated GitHub CLI.
