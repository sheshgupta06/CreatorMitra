# CreatorMitra — Deployment & Infrastructure Architecture

**Document ID:** `CM-OPS-001`  
**Phase:** Phase 2 Specification → **Provisioned in Phase 2 (Local Docker) & Phase 12 (Production Launch)**  
**Primary References:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Sections 12, 23), [`TECH_STACK.md`](../03-architecture/TECH_STACK.md), [`SECURITY.md`](../04-engineering/SECURITY.md)  
**Status:** Phase 2 Baseline

---

## 1. Environment Matrix

| Environment | Frontend | Backend & Workers | Database & Cache | Storage | Purpose |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Local Dev** | Next.js dev/build (`localhost:3000`) | Dockerized FastAPI + Celery worker | Docker PostgreSQL + Redis | Local S3-compatible / mock dir | Feature dev & Pytest/Playwright |
| **Staging** *(Pre-Prod)* | Vercel Preview | AWS EC2/ECS staging container | Managed PostgreSQL + Redis | Private AWS S3 staging bucket | Meta Dev/App Review testing, QA, load & Lighthouse gates |
| **Production** *(Phase 12)* | **Vercel** (Global CDN, custom domain) | **AWS EC2 or ECS** (Dockerized FastAPI + Celery workers + Redis) | **AWS RDS (PostgreSQL)** + Automated Backups + Redis | **AWS S3** (Private bucket, Block Public Access) | Live Creator-First MVP |

---

## 2. Production Topology (`BP-S23`)

```text
[Client Browser (320px..1920px+)]
   ├──► Vercel Edge / Global CDN (Next.js App Router — app.creatormitra.com)
   └──► AWS ALB / WAF / HTTPS (api.creatormitra.com)
            ├──► FastAPI API Containers (ECS/EC2)
            ├──► MCP Streamable HTTP Endpoint (/mcp — Phase 9)
            └──► Celery Workers (ingestion, analytics, ai_jobs, meta_sync)
                     ├──► AWS RDS PostgreSQL (Encrypted at rest, Automated Daily Backups)
                     ├──► Redis (Broker + Cache + Rate Limiter + OAuth CSRF State)
                     ├──► AWS S3 (Private User Upload Archive, Encrypted SSE-S3/KMS)
                     └──► Sentry (Error & Performance Monitoring)
```

---

## 3. CI/CD Pipeline (`GitHub Actions`)

1. **On Pull Request:** Run frontend lint/typecheck/`next build`, backend lint/typecheck/`pytest`, secret scan, and Playwright smoke tests (`TEST_PLAN.md`).
2. **On Merge to `main`:** Build and tag Docker images, deploy Staging, run Alembic migration dry-run/upgrade + smoke health checks (`/api/v1/health/ready`).
3. **Production Promotion (Manual Approval Gate):** Deploy verified release after Phase Quality Gates and Sentry release tagging.

---

## 4. Environment Variable Contract (`.env.example` Blueprint)

No secrets may be committed (`BP-S20 #5`). Required runtime configuration categories (to be templated in `.env.example` during Phase 2 code scaffolding):
- **Core App & Auth:** `APP_ENV`, `API_BASE_URL`, `FRONTEND_URL`, `JWT_SIGNING_KEY`, `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, `COOKIE_DOMAIN`.
- **Database, Cache & Storage:** `DATABASE_URL`, `REDIS_URL`, `AWS_REGION`, `S3_BUCKET_UPLOADS`.
- **Meta Integration (Phase 7):** `META_APP_ID`, `META_APP_SECRET`, `META_REDIRECT_URI`, `OAUTH_TOKEN_ENCRYPTION_KEY`.
- **AI Abstraction (`PD-005`):** `AI_PRIMARY_PROVIDER`, `AI_FALLBACK_PROVIDER`, `GEMINI_API_KEY`, `OPENAI_API_KEY`.
- **Observability:** `SENTRY_DSN`.

---

## 5. Backup, Recovery & Monitoring (`BP-S17`, `BP-S23`)

- **Database Backups:** Automated daily AWS RDS snapshots + point-in-time recovery (PITR) enabled before production launch; periodic restore drill required in Phase 12.
- **Observability:** **Sentry** for frontend/backend/Celery exceptions, structured JSON request logs (`request_id`, `owner_user_id` only—zero tokens/passwords/PII), DB query latency monitoring, and Celery queue backlog alerts exposed in Admin Dashboard (`FR-ADM-03`).
