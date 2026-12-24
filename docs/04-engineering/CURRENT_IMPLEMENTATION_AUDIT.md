# CreatorMitra — Current Implementation Audit (`CM-ENG-025`)

**Document ID:** `CM-ENG-025`  
**Audit Date:** `2026-12-14`  
**Audit Method:** Direct code, schema, dependency, and read-only database inspection (never assuming prior reports without verifying files).

---

## 1. Repository & Stack Verification Summary

| Layer | Expected Stack | Verified Actual Repository State |
| :--- | :--- | :--- |
| **Frontend** | Next.js `15`, TypeScript, Tailwind CSS | `frontend/package.json` uses `next ^15.1.6` (`15.5.29` built), `react ^19.0.0`, `typescript ^5.7.2`, `tailwindcss ^3.4.17`, `vitest ^5.1.2`. Contains foundation landing page `/`, `DD-001` CSS tokens (`globals.css`, `tailwind.config.ts`), UI primitives (`Badge`, `BrandLogo`, `Button`, `Card`, `EmptyState`, `ErrorState`, `LoadingState`), and `apiClient` (`/health`, `/health/ready`). No auth UI, proxy rewrite, or analytics charts/state libs yet. |
| **Backend** | Python, FastAPI, Pydantic `2`, SQLAlchemy `2`, Alembic | `backend/requirements.txt` & `.venv` contain `fastapi==0.168.0`, `pydantic==2.14.4`, `SQLAlchemy==2.0.59`, `alembic==1.20.1`, `asyncpg==0.32.0`, `redis==5.3.1`, `httpx==0.29.0`, `PyJWT==2.15.1`, `cryptography==46.0.7`, `structlog==25.5.0`, `pytest==9.2.0`, `ruff==0.17.7`, `mypy==1.20.2`. Note: `python-multipart`, `celery`, `pandas`, `numpy`, `argon2-cffi`, AI SDKs, and `mcp` are **not** installed yet. |
| **Database & Cache** | PostgreSQL + Redis + Docker | `docker-compose.yml` defines `postgres:16-alpine` (`:55432`), `redis:7-alpine` (`:6379`), `backend`, `frontend`. No Celery worker containers yet. Live Supabase is PostgreSQL `17.12` (managed DB only; zero `auth.users` rows, zero `public` rows). |

---

## 2. Exact Verified Backend Code State (`backend/app/`)

### 2.1 Implemented & Tested Modules
1. **`app/main.py`, `app/core/exceptions.py`, `app/core/logging.py`:**
   - FastAPI modular monolith entrypoint with explicit CORS allowlists, `X-Request-ID` tracing middleware, standardized `{ "error": { code, message, request_id, details } }` envelope, and `structlog` JSON logging with `SENSITIVE_KEYS` secret redaction.
2. **`app/core/config.py` & `app/database/session.py`:**
   - `Settings` with async `asyncpg` URL normalization, `DIRECT_DATABASE_URL` preference for Alembic (`migrations/env.py`), Transaction Pooler `NullPool`/`statement_cache_size=0` support, fail-closed `staging`/`production` secret checks, `set_tenant_context(db, user_id)` (`set_config('app.current_user_id', ..., true)`), and `set_deletion_code_context`.
3. **`app/core/security.py`:**
   - `create_access_token()`, `decode_access_token()`, `get_current_principal()`, `verify_active_user_in_db()`, `get_active_principal_and_db()` (combines JWT verification + transaction-local RLS context + active DB check), `require_role()`, `verify_csrf_request()` (Origin/Referer + constant-time `X-CSRF-Token`), and `enforce_resource_owner()`.
4. **`app/modules/auth/session_service.py` (`SessionService`):**
   - SHA-256 refresh token hashing, `user_sessions` persistence, token-family rotation + reuse revocation (`SESSION_REUSE_DETECTED`), and pre-auth `rotate_session_preauth()` calling PostgreSQL `rotate_refresh_session_by_hash`.
5. **`app/modules/auth/token_vault.py` (`TokenVaultService`):**
   - `MultiFernet` symmetric encrypt/decrypt/rotate using `Settings.token_encryption_key_ring` & `token_encryption_key_version`, failing closed on missing keys, tampered/wrong-key ciphertext (`TokenDecryptionError`), or unsupported key versions (`UnsupportedKeyVersionError`), with secret-safe `__repr__` and logs.
6. **`app/models/core.py` & Alembic `0001`–`0003`:**
   - Implemented `8` entities (`User`, `UserRole`, `UserSession`, `DataSource`, `DataImportJob`, `SocialAccount`, `OAuthToken`, `DataDeletionRequest`) + `alembic_version`.
   - All `9` tables have `ENABLE ROW LEVEL SECURITY` (`Stage 3B` Data API locked down, `creatormitra_app` `NOBYPASSRLS` granted scoped DML + `12` RLS policies).
   - **Important DB Constraint Observed for Milestone 1:** `DataSource.source_type` enforces `CHECK (source_type IN ('meta_api', 'user_upload', 'synthetic_demo', 'public_dataset', 'paid_provider'))`, and `creatormitra_app` has `SELECT`-only access (`audit_status = 'verified'`) on `data_sources` plus owner-scoped `ALL` on `data_import_jobs`.
7. **`app/modules/ingestion/repository.py` (`ImportJobRepository`):**
   - Existing owner-scoped queries (`create_for_owner`, `list_for_owner`, `get_for_owner`), **currently without upload parsing, validation, normalization, API routes, or synthetic demo endpoints**.
8. **`app/api/v1/router.py` & `health.py`:**
   - Only `/api/v1/health` and `/api/v1/health/ready` are mounted.

### 2.2 Empty / Unimplemented Domain Packages
- `app/modules/admin/__init__.py`
- `app/modules/ai_engine/__init__.py`
- `app/modules/instagram/__init__.py`
- `app/modules/intelligence/__init__.py`
- `app/modules/reel_studio/__init__.py`
- Missing tables (`11` documented active entities not yet migrated): `creator_profiles`, `media`, `media_insights`, `media_performance_history`, `audience_insights`, `analysis_reports`, `ai_recommendations`, `content_ideas`, `ai_usage_logs`, `mcp_audit_logs`.

---

## 3. Critical Blockers & Known Architectural Conflicts

1. **Migration `0003` Authentication Conflict (`CRITICAL` — Unresolved in Code):**
   - `users` at `0003` dropped `password_hash`, `google_sub`, `is_email_verified`, forced `email` nullable, locked `CHECK (auth_provider = 'instagram')`, and changed `user_roles` to `('user', 'admin')` with `uq_user_roles_single_admin`.
   - Option 1 target specs (`MIGRATION_0004_DESIGN.md`, `AUTHENTICATION_ARCHITECTURE_CORRECTION_PLAN.md`, `AUTHENTICATION_API_SPEC.md`, Proposed `AD-017`) are **documented only** and **NOT yet executed or migrated**, leaving platform auth endpoints (`/auth/signup`, `/login`, `/google`, `/verify-email`, `/reset-password`) unimplemented.
2. **Meta Unified Login Uncertainty (`HIGH`):**
   - Current Meta app uses *Instagram API with Unified Login* (`General` variation, `SUAT`, `instagram_basic`, `instagram_manage_insights`, `instagram_manage_messages`, `instagram_manage_comments`).
   - Multi-user SaaS creator compatibility under `SUAT` is **unverified**, and `instagram_manage_insights` is **not App Review approved or verified via an actual API request**. Meta OAuth implementation must stay behind a provider abstraction and must not hardcode legacy Instagram Login assumptions or assume SUAT works for independent creators.
3. **Backup Restore Compatibility Finding (`MEDIUM`):**
   - Isolated local verification on PostgreSQL `18.4` proved `supabase_pre_0003_public.dump` (`pg_restore` exit `1`, `40` errors) and `supabase_pre_0003_public.sql` (`psql` exit `3`) emit Supabase-specific `SET (pg_attver=...)` errors on standard PostgreSQL unless stripped prior to restore. Pre-`0004` backups must be restore-verified before executing any future schema migration.
4. **File Upload Runtime Dependency Observation (`LOW` — Solved Without Extra Packages):**
   - `python-multipart` is not installed in `backend/.venv`, so using FastAPI `UploadFile = File(...)` directly would fail at route registration; Milestone 1 must handle `multipart/form-data`, `application/json`, and `text/csv` safely via bounded streaming + stdlib MIME parsing or explicit JSON envelope without adding unnecessary packages.
