# CreatorMitra — Development Execution Plan (`CM-PM-006`)

**Document ID:** `CM-PM-006`  
**Date:** `2026-12-14`  
**Product:** CreatorMitra — AI-Powered Creator Intelligence & Growth Platform  
**Architecture:** Modular Monolith (`Next.js 15 + FastAPI + PostgreSQL/SQLAlchemy 2/Alembic + Redis + Docker`)

---

## 1. Milestone Strategy (Respecting Security & Auth Boundaries)

Because CreatorMitra's authentication schema (`0003`) has an open Option 1 correction (`Migration 0004` not yet approved for DB execution) and Meta App Review / Unified Login multi-user compatibility remain pending, development proceeds safely in **non-breaking incremental milestones**:

---

## 2. Milestone 1 — Safe Data Collection Engine Foundation *(Immediate Scope)*

**Constraint Compliance:** Uses **existing** `DataSource`, `DataImportJob`, `ImportJobRepository`, `get_active_principal_and_db` (with `set_tenant_context` RLS), and `verify_csrf_request()`. **Zero database migrations, zero `.env` changes, zero `SessionService` / `TokenVaultService` changes, and zero unapproved dependencies.**

### Deliverables in Milestone 1 (`backend/app/modules/ingestion/` & `app/api/v1/ingestion.py`)
1. **Strict Ingestion Schemas (`schemas.py`):**
   - Explicit provenance tracking (`user_upload`, `synthetic_demo`, `instagram_api`, mapped safely to existing DB `DataSource.source_type` values `'user_upload'`, `'synthetic_demo'`, `'meta_api'` — never mixing `public_dataset` with private Insights).
   - Strict nullable metric normalization (`views`, `reach`, `likes`, `comments`, `shares`, `saves`, computed `engagement_rate_by_reach` / `save_rate` only when valid denominators exist — never fabricating missing values).
   - Data quality report (`completeness_score`, `rows_total`, `rows_accepted`, `rows_rejected`, `duplicate_rows_skipped`, structured warnings/errors) and `DataImportJob` summary schemas.
2. **Secure File Validation, Parsing, Normalization & Deduplication (`validation.py`):**
   - Streaming byte-size cap (`Settings.ingestion_max_upload_bytes`, default `2 MiB`), max row cap (`Settings.ingestion_max_rows`, default `5,000`), extension & MIME checks (`.csv`, `.json`), binary/null-byte & encoding rejection, CSV formula-injection neutralization (`=`, `+`, `-`, `@`, `\t`, `\r`), and prohibited third-party PII field rejection (`email`, `phone`, `top_comments`, `tagged_users`, etc.).
   - Deterministic batch deduplication (`external_media_id` -> `shortcode` -> `(media_type, published_at, caption_digest)`).
3. **Synthetic Demo Dataset (`synthetic_demo.py`):**
   - Deterministic, explicitly labeled `synthetic_demo` (`is_synthetic=True`, `license_reference="internal_synthetic_demo"`) profile + media dataset processed through the exact same normalization & quality pipeline for unblocked downstream analytics development.
4. **Future Instagram API Provider Abstraction (`connectors.py`):**
   - `IngestionSourceAdapter` protocol + `UserUploadAdapter`, `SyntheticDemoAdapter`, and `FutureInstagramApiAdapter` (`instagram_api` provenance, failing closed `501 INTEGRATION_NOT_ENABLED` until Option 1 auth + Meta Unified Login/App Review verification).
5. **Owner-Scoped Repository & Service (`repository.py`, `service.py`):**
   - Safe `ImportJobRepository` extensions preserving existing methods, persisting `DataImportJob` status (`queued -> processing -> completed/failed`) and sanitized `error_summary_json` strictly under `owner_user_id` & `creatormitra_app` RLS.
6. **Authenticated Ingestion API (`api/v1/ingestion.py`):**
   - `POST /api/v1/uploads/import` (`multipart/form-data`, `application/json`, or `text/csv` — zero `python-multipart` requirement)
   - `GET /api/v1/uploads/jobs` (paginated owner jobs)
   - `GET /api/v1/jobs/{job_id}` (owner-isolated single job status)
   - `GET /api/v1/ingestion/demo-dataset` (isolated `synthetic_demo` dataset)
   - `GET /api/v1/ingestion/sources` (verified DB `data_sources` + adapter capability status)
7. **Tests:** Comprehensive unit tests (`test_ingestion_pipeline.py`) + PostgreSQL RLS integration tests (`test_ingestion_api_integration.py` on isolated `creatormitra_test` under `creatormitra_app`).

---

## 3. Subsequent Milestones (Gated on Explicit Reviews/Approvals)

| Milestone | Scope | Gate / Prerequisite |
| :--- | :--- | :--- |
| **Milestone 2 — Auth Architecture Correction (`Option 1`)** | Reviewed `Migration 0004` (`users` email/password/Google, `user_verification_tokens`, `creator`/`brand`/`admin`), `Argon2id` auth, Email Verification, Password Reset, Google OIDC + PKCE, Super-Admin CLI bootstrap, Next.js auth UI & proxy (`AD-014`). | Explicit owner sign-off on [`MIGRATION_0004_DESIGN.md`](./MIGRATION_0004_DESIGN.md) & `SECURITY DEFINER` security review. |
| **Milestone 3 — Analytics Persistence & Async Workers** | Alembic migration adding `creator_profiles`, `media`, `media_insights`, `media_performance_history`, `audience_insights` with `ENABLE ROW LEVEL SECURITY`; Celery workers + Redis broker + optional S3 object store. | Milestone 1 + Milestone 2 complete. |
| **Milestone 4 — Creator Intelligence & AI Engine** | Profile Intelligence, Content Analyzer, Performance Analytics (`Modules 1, 3, 4, 5`), AI Growth Strategy (`Module 7` — Gemini/OpenAI provider abstraction + `ai_usage_logs`), AI Reel Studio v1 (`Module 8`). | Milestone 3 complete. |
| **Milestone 5 — Post-Login Meta Integration & Insights** | `MetaOAuthProvider` adapter verified against current Meta Unified Login / Graph API capabilities (`Modules 2, 6`), App Review (`Advanced Access`), `instagram_manage_insights` live verification, webhooks. | Milestone 2 + Meta Dashboard verification + App Review. |
| **Milestone 6 — MCP Server, Deferred Modules & Launch** | Python MCP SDK (`Module 11`), Phase 10 ML, Phase 11 (`Brand`, `Creator Discovery`, `Content Calendar`, `Proposed Module 13`), CI/CD, Playwright E2E, AWS/Vercel deployment. | Milestones 4–5 complete. |
