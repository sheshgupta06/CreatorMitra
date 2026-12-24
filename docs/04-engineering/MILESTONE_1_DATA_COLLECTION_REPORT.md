# CreatorMitra — Milestone 1: Data Collection Engine Implementation Report (`CM-ENG-026`)

**Document ID:** `CM-ENG-026`  
**Date:** `2026-12-14`  
**Scope Implemented:** Safe Milestone 1 Data Collection Engine (no migrations, no `.env` edits, no `TokenVaultService` / `SessionService` modifications, zero unapproved dependencies)  
**Supporting Planning Docs:** [`CURRENT_IMPLEMENTATION_AUDIT.md`](./CURRENT_IMPLEMENTATION_AUDIT.md), [`DEVELOPMENT_EXECUTION_PLAN.md`](./DEVELOPMENT_EXECUTION_PLAN.md)

---

## 1. Files Created / Modified

| File | Action | Summary |
| :--- | :---: | :--- |
| [`docs/04-engineering/CURRENT_IMPLEMENTATION_AUDIT.md`](./CURRENT_IMPLEMENTATION_AUDIT.md) | Created | Verified repository, dependency, DB schema, backup (`pg_attver` finding), auth conflict, and Meta status audit (`CM-ENG-025`). |
| [`docs/04-engineering/DEVELOPMENT_EXECUTION_PLAN.md`](./DEVELOPMENT_EXECUTION_PLAN.md) | Created | Phased milestone execution plan keeping Auth (`0004`) and Meta OAuth safely gated (`CM-PM-006`). |
| [`backend/app/core/config.py`](../../backend/app/core/config.py) | Modified | Added `ingestion_max_upload_bytes` (`2 MiB` default) and `ingestion_max_rows` (`5,000` default). |
| [`backend/app/modules/ingestion/schemas.py`](../../backend/app/modules/ingestion/schemas.py) | Created | Strict Pydantic v2 provenance (`user_upload`, `synthetic_demo`, `instagram_api` -> DB `meta_api`), nullable metrics, quality reports, job summaries, and API DTOs. |
| [`backend/app/modules/ingestion/validation.py`](../../backend/app/modules/ingestion/validation.py) | Created | Traversal-safe filename check, byte/MIME/UTF-8/binary validation, formula-injection neutralization, CSV/JSON parsing, deduplication, prohibited PII rejection, and quality scoring. |
| [`backend/app/modules/ingestion/synthetic_demo.py`](../../backend/app/modules/ingestion/synthetic_demo.py) | Created | Deterministic explicitly marked `synthetic_demo` creator profile + 5-item media dataset. |
| [`backend/app/modules/ingestion/connectors.py`](../../backend/app/modules/ingestion/connectors.py) | Created | `IngestionSourceAdapter` protocol + `UserUploadAdapter`, `SyntheticDemoAdapter`, and fail-closed `FutureInstagramApiAdapter` (`501 INTEGRATION_NOT_ENABLED`). |
| [`backend/app/modules/ingestion/repository.py`](../../backend/app/modules/ingestion/repository.py) | Modified | Preserved existing owner-scoped methods; added `list_for_owner_paginated`, `mark_processing`, `mark_completed`, `mark_failed`, and verified `DataSource` RLS queries. |
| [`backend/app/modules/ingestion/service.py`](../../backend/app/modules/ingestion/service.py) | Created | `IngestionService` orchestrating validation, verified `data_sources` resolution, job tracking, normalization, and structured logging. |
| [`backend/app/api/v1/ingestion.py`](../../backend/app/api/v1/ingestion.py) | Created | Authenticated/CSRF-protected API routes + OpenAPI contracts without requiring `python-multipart`. |
| [`backend/app/api/v1/router.py`](../../backend/app/api/v1/router.py) | Modified | Mounted `ingestion.router` under `/api/v1`. |
| [`backend/tests/test_ingestion_pipeline.py`](../../backend/tests/test_ingestion_pipeline.py) | Created | `5` unit tests covering file/MIME/encoding checks, normalization, formula neutralization, dedup, PII rejection, synthetic demo, and Instagram adapter guard. |
| [`backend/tests/test_ingestion_api_integration.py`](../../backend/tests/test_ingestion_api_integration.py) | Created | `3` HTTP + PostgreSQL `creatormitra_app` (`NOBYPASSRLS`) RLS integration tests covering auth/CSRF, multipart CSV + JSON upload, cross-tenant isolation, demo dataset, and verified-source fail-closed guards. |
| [`docs/04-engineering/MILESTONE_1_DATA_COLLECTION_REPORT.md`](./MILESTONE_1_DATA_COLLECTION_REPORT.md) | Created | This Milestone 1 completion report (`CM-ENG-026`). |

---

## 2. API Endpoints & Provenance Implemented (`/api/v1`)

| Method | Path | Auth & Security | Behavior |
| :--- | :--- | :---: | :--- |
| `POST` | `/api/v1/uploads/import` | JWT + Active DB + RLS (`get_active_principal_and_db`) + `verify_csrf_request()` | Bounded upload (`multipart/form-data`, `application/json` envelope/array, or `text/csv`); validates size, filename, MIME, UTF-8, PII rules, dedup, & quality; persists `DataImportJob` (`user_upload`). |
| `GET` | `/api/v1/uploads/jobs` | JWT + Active DB + RLS | Paginated (`page`, `page_size`) owner-only list of `DataImportJob`s. |
| `GET` | `/api/v1/jobs/{job_id}` | JWT + Active DB + RLS | Owner-isolated job status lookup (`404 JOB_NOT_FOUND` across tenants). |
| `GET` | `/api/v1/ingestion/demo-dataset` | JWT + Active DB + RLS | Isolated deterministic `synthetic_demo` dataset (`is_synthetic=True`), never mixed with real metrics. |
| `GET` | `/api/v1/ingestion/sources` | JWT + Active DB + RLS | Lists verified `data_sources` visible via RLS alongside source adapter readiness (`instagram_api` marked disabled until Meta verification). |

---

## 3. Quality Gate Results (After Final Edit)

| Check | Scope | Result |
| :--- | :--- | :---: |
| **Ruff (`ruff check app tests`)** | All `backend/app` and `backend/tests` | **PASS** (`All checks passed!`) |
| **Mypy (`mypy app tests`)** | `47` source files in `backend/app` & `tests` | **PASS** (`Success: no issues found in 47 source files`) |
| **Pytest (`pytest -v`)** | Isolated ephemeral PostgreSQL `18.4` (`creatormitra_test`, `creatormitra_app` `NOBYPASSRLS`) | **PASS** (`46 passed, 0 failed, 0 skipped` in `27.70s`, `1` pre-existing Starlette `HTTP_422_UNPROCESSABLE_ENTITY` warning) |
| **Frontend Lint / Build** | Not re-run (`0` files modified in `frontend/`) | **Unchanged** *(already verified passing in prior audit)* |
| **`.env` Hygiene** | `git check-ignore -v backend/.env .env` | **PASS** (`backend/.env` and `.env` ignored & untouched) |

---

## 4. Security Findings, Known Blockers & Next Milestone

- **Security Findings Verified:**
  1. `creatormitra_app` `NOBYPASSRLS` + transaction-local `set_tenant_context()` strictly isolates `data_import_jobs` between users (`User B` sees `0` jobs and receives `404` on `User A` IDs) and hides unverified `data_sources` (`pending`/`rejected`).
  2. Fails closed (`503 DATA_SOURCE_NOT_CONFIGURED`) if no verified `'user_upload'` entry exists in `data_sources`, rejects prohibited third-party PII fields (`PROHIBITED_PII_FIELD`), neutralizes CSV formula prefixes, and prevents missing-metric fabrication (`None` preserved).
  3. Zero modifications made to live Supabase, Alembic migrations, `SessionService`, or `TokenVaultService`.
- **Known Blockers:**
  1. **Migration `0004` / Platform Auth (`Option 1`):** `users` still at `0003` (`auth_provider = 'instagram'`); `/auth/signup`, `/login`, `/google`, `/verify-email`, `/reset-password` remain blocked pending review/execution of `MIGRATION_0004_DESIGN.md` (and clean pre-`0004` backup export verification without `pg_attver`).
  2. **Persisted Normalized Media / Profile Tables:** `creator_profiles`, `media`, `media_insights`, `media_performance_history`, and `audience_insights` are not migrated yet, so Milestone 1 persists `DataImportJob` audit records and returns normalized payloads without writing media rows to DB yet.
  3. **Meta Unified Login & App Review:** Multi-user SUAT compatibility and `instagram_manage_insights` remain unverified externally.
- **Next Recommended Milestone:** **Milestone 2 — Reviewed Auth Correction (`Migration 0004` + Platform Auth + Super-Admin CLI Bootstrap)** or, if media persistence is prioritized first while Auth `0004` is reviewed, Milestone 3 ingestion storage migration (`creator_profiles`, `media`, `media_insights`) once authorized.
