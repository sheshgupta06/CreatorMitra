# CreatorMitra — Phase 3.1 Engineering Remediation Report

**Document ID:** `CM-ENG-006`  
**Phase:** Phase 3.1 Remediation *(Following `CM-ENG-005` Phase 3 Final Engineering Review)*  
**Primary References:** [`PHASE_3_FINAL_REVIEW.md`](./PHASE_3_FINAL_REVIEW.md), [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md), [`SECURITY.md`](./SECURITY.md), [`API_SPEC.md`](../03-architecture/API_SPEC.md), [`DECISIONS.md`](../03-architecture/DECISIONS.md)  
**Status:** Complete — Awaiting Explicit Approval for Next Phase

---

## 1. Files Created & Modified

### Created (6 Code/Migration/Test Files + This Report)
- [`backend/app/core/security.py`](../../backend/app/core/security.py) — SHA-256 refresh token hashing, opaque token generation, JWT access helpers, CSRF origin + double-submit validation, server-side `get_current_principal`, and `enforce_resource_owner`.
- [`backend/app/models/core.py`](../../backend/app/models/core.py) — Core ORM models (`User`, `UserRole`, `UserSession`, `DataSource`, `DataImportJob`) only.
- [`backend/app/modules/auth/session_service.py`](../../backend/app/modules/auth/session_service.py) — `SessionService` implementing hashed refresh persistence, rotation chains, family-wide reuse revocation, and logout revocation.
- [`backend/app/modules/ingestion/repository.py`](../../backend/app/modules/ingestion/repository.py) — `ImportJobRepository` enforcing server-derived `owner_user_id` scoping.
- [`backend/migrations/versions/0002_core_auth_and_ingestion_foundation.py`](../../backend/migrations/versions/0002_core_auth_and_ingestion_foundation.py) — Alembic migration creating the 5 core foundation tables, constraints, FKs, and indexes.
- [`backend/tests/test_database_integration.py`](../../backend/tests/test_database_integration.py) & [`backend/tests/test_user_isolation.py`](../../backend/tests/test_user_isolation.py) — Isolated PostgreSQL integration & cross-user isolation tests.
- [`docs/04-engineering/PHASE_3_1_REMEDIATION_REPORT.md`](./PHASE_3_1_REMEDIATION_REPORT.md) — This report.

### Modified
- **Documentation:** [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md), [`SECURITY.md`](./SECURITY.md), [`API_SPEC.md`](../03-architecture/API_SPEC.md), [`DECISIONS.md`](../03-architecture/DECISIONS.md) (`AD-009`, `AD-010`).
- **Backend Configuration & Runtime:** [`backend/app/core/config.py`](../../backend/app/core/config.py), [`backend/app/core/logging.py`](../../backend/app/core/logging.py), [`backend/app/main.py`](../../backend/app/main.py), [`backend/app/models/__init__.py`](../../backend/app/models/__init__.py), [`backend/migrations/env.py`](../../backend/migrations/env.py), [`backend/requirements.txt`](../../backend/requirements.txt), [`backend/.env.example`](../../backend/.env.example), [`.env.example`](../../.env.example).
- **Backend Tests:** [`backend/tests/test_config.py`](../../backend/tests/test_config.py), [`backend/tests/test_exceptions_and_logging.py`](../../backend/tests/test_exceptions_and_logging.py).
- **Frontend Dependencies:** [`frontend/package.json`](../../frontend/package.json) & `frontend/package-lock.json` (`vitest` upgraded `2.1.9` → `5.1.2`).

*(No Instagram OAuth, Meta API sync, AI generation, Reel Studio, Creator analytics, MCP server, ML training, or production deployment code was implemented.)*

---

## 2. Database Schema Changes

- **Resolved Missing Session Persistence (`AD-009`):** Added `user_sessions` entity (`id`, `user_id` FK `users.id ON DELETE CASCADE`, `token_family_id`, `refresh_token_hash` unique SHA-256 hex digest, `replaced_by_session_id` self-FK `ON DELETE SET NULL`, `expires_at`, `revoked_at`, `revoked_reason`, timestamps) with indexes on `user_id`, `token_family_id`, and `expires_at`.
- **Implemented 5 Core Foundation Tables Only (`0002_core_auth_and_ingestion`):**
  1. `users` (`email` unique, `google_sub` unique, `auth_provider` check constraint)
  2. `user_roles` (`user_id` cascade FK, `UNIQUE(user_id, role)`, `role` check `creator`/`admin`)
  3. `user_sessions` (hashed refresh token rotation + family reuse revocation)
  4. `data_sources` (`source_type` & `audit_status` check constraints)
  5. `data_import_jobs` (`owner_user_id` cascade FK, `data_source_id` `RESTRICT` FK, status/format/non-negative row checks, `(owner_user_id, created_at)` index)
- **Live DB Verification:** `alembic upgrade head` → `0002_core_auth_and_ingestion (head)`; `alembic check` → `No new upgrade operations detected.` Business tables (`social_accounts`, `oauth_tokens`, `creator_profiles`, `media`, etc.) remain deferred to Phases 4–9.

---

## 3. Security Improvements (`AD-010`)

- **CORS Hardening:** Replaced wildcard `allow_methods=["*"]` and `allow_headers=["*"]` in [`main.py`](../../backend/app/main.py) with explicit allowlists (`GET, POST, PUT, PATCH, DELETE, OPTIONS` and `Authorization, Content-Type, X-CSRF-Token, X-Request-ID`). `Settings` rejects wildcard `*` in `cors_origins`, `cors_allowed_methods`, and `cors_allowed_headers`.
- **Startup Production Validation:** When `app_env` is `staging` or `production`, `Settings` fails closed on startup if `JWT_SIGNING_KEY` is missing/placeholder/`< 32` chars, if default dev database credentials (`creatormitra`) are present, if `COOKIE_SECURE` is `false`, if any `CORS_ORIGINS` entry uses `http://`, or if `APP_DEBUG` is `true`.
- **CSRF & Log Redaction:** Added `verify_csrf_request` (Origin/Referer allowlist + constant-time double-submit `X-CSRF-Token` validation) and extended `redact_sensitive_fields` to mask `jwt_signing_key`, `refresh_token_hash`, `csrf_token`, `x-csrf-token`, `database_url`, and all password/secret/token/cookie keys.

---

## 4. Frontend `npm audit` Before / After Comparison

Upgraded **`vitest`** (`devDependency` only) from `2.1.9` to **`5.1.2`** cleanly without `--force` and without touching Next.js `15.5.29` or production runtime packages:

| Metric | Before (Phase 3 Review) | After (Phase 3.1) | Change |
| :--- | :---: | :---: | :---: |
| **Total Vulnerabilities** | **8** | **2** | **-6 resolved** |
| Critical | 2 (`vitest`, `tinypool`) | **0** | **-2 resolved** |
| High | 2 (`vite`, nested `postcss`) | **1** (nested `postcss`) | **-1 resolved** |
| Moderate | 4 (`@vitest/mocker`, `esbuild`, `vite-node`, `next`) | **1** (`next` via nested `postcss`) | **-3 resolved** |

- **Post-Upgrade Frontend Checks:** `npm run lint` (`0` warnings/errors), `npm run typecheck` (`0` errors), `npm test` (`vitest 5.1.2`, `4/4` passed), `npm run build` (`next build` succeeded).

---

## 5. Isolated PostgreSQL Integration Test Results

Executed inside the Docker network against a dedicated **`creatormitra_test`** database (`TEST_DATABASE_URL`, enforced by safety guard rejecting any non-test database name; dev DB `creatormitra` untouched during test mutations):
- **Suite Result:** **`16 passed`** (`10.13s`) across unit, PostgreSQL integration, and user isolation suites:
  - `test_postgres_connectivity_and_migrations_up_down_roundtrip`: Verified live `SELECT 1`, all 6 tables (`alembic_version` + 5 core tables), Alembic `downgrade 0001_foundation_baseline` → `upgrade head` → `alembic check` roundtrip.
  - `test_transaction_rollback_does_not_persist`: Verified explicit rollback leaves zero rows.
  - `test_model_constraints_and_foreign_key_behaviors`: Verified `users.email` uniqueness, `user_roles` check constraint, `ON DELETE RESTRICT` blocking `DataSource` deletion when referenced by `DataImportJob`, and `ON DELETE CASCADE` removing dependent roles/jobs on `User` deletion.
  - `test_session_persistence_rotation_reuse_detection_and_revocation`: Verified `refresh_token_hash` is 64-char SHA-256 (never plaintext), rotation links `replaced_by_session_id` within `token_family_id`, re-presenting a rotated token revokes the entire `token_family_id` (`401 SESSION_REUSE_DETECTED`), and logout sets `revoked_reason = 'logout'`.

---

## 6. User Isolation Test Results

- `test_user_isolation_and_server_side_ownership_enforcement` (**PASSED** against live PostgreSQL `creatormitra_test`):
  - Missing or forged JWT bearer token → **`401 Unauthorized`** (server-side enforcement).
  - Request payload attempting `"owner_user_id": "<other user>"` → **`422 Validation Error`** (`extra="forbid"`).
  - `User A` lists only `User A`'s `data_import_jobs`; `User B` sees `[]`.
  - `User B` requesting `User A`'s `job_id` → **`403 FORBIDDEN`** (`enforce_resource_owner`).
  - `User A` requesting own `job_id` → **`200 OK`**.

---

## 7. Remaining Vulnerabilities & Risks

1. **Unresolved Build-Time Advisory (`next@15.5.29` → nested `postcss@8.4.31`):**
   - Root `postcss` is `8.5.35` (patched), but `next@15.5.29` internally pins `postcss@8.4.31` (`GHSA-6g55-p6wh-862q`, `GHSA-r28c-9q8g-f849`, `GHSA-qx2v-qp2m-jg93`, `GHSA-fxqj-rqcc-2cmp`). Remediating requires a **major upgrade to `next@16.5.1`** (which also removes `next lint`).
   - **Risk Assessment:** **Low runtime risk**—PostCSS executes strictly at build time on trusted local project CSS files and is not exposed to untrusted user CSS in the standalone Next.js runtime server. Schedule Next.js `16.x` migration intentionally in a dedicated upgrade PR.
2. **Auth Implementation Dependencies Deferred to Auth Phase:** `argon2-cffi` password hashing, auth HTTP endpoints (`/signup`, `/login`, `/refresh`, `/logout`, Google OAuth), and Playwright E2E browser tests remain out of Phase 3.1 scope and must be completed before feature rollout.
3. **Local Windows Host Port `5432` Collision:** Native host runs still require `POSTGRES_PORT=5433` or running via Docker (`creatormitra-backend`).

---

## 8. Phase 4 Readiness Verdict

**VERDICT: GO FOR PHASE 3-AUTH / PHASE 4 DATA COLLECTION FOUNDATION**

All Phase 3.1 remediation objectives are verified: `user_sessions` design and migration are live, CORS/CSRF/startup secret guards are enforced and tested, critical/high dev dependency vulnerabilities are resolved (`8 → 2`, `0` critical), and isolated PostgreSQL integration + cross-user isolation tests pass `16/16`.

Waiting for explicit approval before starting the next phase.
