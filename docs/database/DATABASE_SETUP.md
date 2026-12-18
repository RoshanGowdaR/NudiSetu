# Local PostgreSQL 16 Database Setup & Operations Guide

**Project:** NudiSetu  
**Database:** PostgreSQL 16 (Alpine-based Container)  
**Authoritative Status:** Primary ACID System of Record (ADR-0002)  
**Binding:** `127.0.0.1:5432` (Strict Localhost Only)  

---

## 1. Overview & Architecture

NudiSetu uses a self-hosted PostgreSQL 16 instance running in a container managed by Docker Compose. Hosted cloud databases (such as hosted Supabase or Firebase Firestore) are not used for primary persistence, adhering to the local-first security architecture (ADR-0001, ADR-0002).

---

## 2. Prerequisites & Resource Checks

Before starting the database container, ensure workstation resources satisfy safety requirements:
1. **Available RAM:** At least **4.0 GB** of free physical memory.
2. **Available Disk Space:** At least **10 GB** free on drive `C:`.
3. **Docker Engine:** Docker Desktop installed and running in Linux container mode (`desktop-linux` context).

To verify system readiness via PowerShell:
```powershell
# Check Docker daemon connectivity
docker info

# Check available physical RAM
$os = Get-CimInstance Win32_OperatingSystem
[math]::Round($os.FreePhysicalMemory / 1MB, 2)
```

---

## 3. Configuration & Credential Management

- Configuration is stored in `.env` (strictly ignored by Git).
- A template with placeholders is maintained in `.env.example`.
- Connection parameters:
  - `POSTGRES_DB`: `nudisetu_db`
  - `POSTGRES_USER`: `nudisetu_user`
  - `POSTGRES_PASSWORD`: *(Randomly generated 32-character secret in `.env`)*
  - `POSTGRES_HOST`: `127.0.0.1`
  - `POSTGRES_PORT`: `5432`
  - `DATABASE_URL`: `postgresql+asyncpg://nudisetu_user:<PASSWORD>@127.0.0.1:5432/nudisetu_db`

---

## 4. Docker Compose Operations

### Starting PostgreSQL
```powershell
docker compose up -d postgres
```

### Checking Container Health
```powershell
docker compose ps
docker compose logs -f postgres
```
The health check executes:
```bash
pg_isready -U nudisetu_user -d nudisetu_db -h 127.0.0.1
```
The container status will transition from `starting` to `healthy` once ready.

### Stopping PostgreSQL
```powershell
# Stop container without removing data volume
docker compose down

# Stop container and clean all state (CAUTION: wipes database)
# docker compose down -v
```

---

## 5. Alembic Migration Operations

All schema definitions are managed through Alembic and SQLAlchemy metadata (`nudisetu.storage.models.Base.metadata`).

### Running Pending Migrations
```powershell
.\.venv\Scripts\alembic upgrade head
```

### Checking Current Migration Version
```powershell
.\.venv\Scripts\alembic current
```

### Viewing Migration History
```powershell
.\.venv\Scripts\alembic history --verbose
```

### Creating a New Migration
When new ORM models are introduced in `nudisetu.storage.models`:
```powershell
.\.venv\Scripts\alembic revision --autogenerate -m "describe_changes_here"
```

### Rolling Back a Migration
```powershell
# Roll back by one revision
.\.venv\Scripts\alembic downgrade -1

# Roll back to baseline
.\.venv\Scripts\alembic downgrade base
```

---

## 6. Security Guarantees

1. **Localhost Binding:** PostgreSQL port `5432` is bound specifically to `127.0.0.1`. It does not listen on `0.0.0.0` or local network interfaces.
2. **No Default Passwords:** Production and development passwords are never hardcoded or defaulted to common defaults.
3. **Low Memory Footprint:** Container resources are capped at 512 MB memory limit and 256 MB reservation, ensuring minimal impact on workstation responsiveness.
