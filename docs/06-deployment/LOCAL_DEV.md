# CreatorMitra — Local Development Guide

**Document ID:** `CM-OPS-002`  
**Phase:** Phase 3 — Project Foundation  
**Primary References:** [`DEPLOYMENT.md`](./DEPLOYMENT.md), [`TEST_PLAN.md`](../04-engineering/TEST_PLAN.md), [`SECURITY.md`](../04-engineering/SECURITY.md)

---

## 1. Prerequisites

- **Node.js:** v22+ / v24+ with `npm`
- **Python:** 3.12+ / 3.13+
- **Docker Desktop** with Docker Compose

---

## 2. Environment Setup (No Real Secrets in Git)

1. Copy root environment template:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Copy backend and frontend templates if running services natively outside Docker:
   ```powershell
   Copy-Item backend\.env.example backend\.env
   Copy-Item frontend\.env.example frontend\.env.local
   ```
3. Never commit `.env` or `.env.local`.

---

## 3. Running via Docker Compose

Start PostgreSQL, Redis, FastAPI Backend, and Next.js Frontend:
```powershell
docker compose up -d --build
```

Run Alembic database migrations against PostgreSQL:
```powershell
docker compose exec backend alembic upgrade head
```

Verify health endpoints:
- Backend Liveness: `http://localhost:8000/api/v1/health`
- Backend Readiness (DB + Redis): `http://localhost:8000/api/v1/health/ready`
- Frontend: `http://localhost:3000`

Stop containers:
```powershell
docker compose down
```

---

## 4. Native Local Development & Quality Checks

### Backend (`backend/`)
> **Windows Port Note:** If a local PostgreSQL service already occupies host port `5432`, set `POSTGRES_PORT=5433` in root `.env` (and port `5433` in `backend/.env`) before running native Alembic/Uvicorn commands, or execute migrations inside Docker via `docker compose exec backend alembic upgrade head`.

```powershell
cd backend
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\mypy.exe app tests
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### Frontend (`frontend/`)
```powershell
cd frontend
npm run lint
npm run typecheck
npm test
npm run build
npm run dev
```
