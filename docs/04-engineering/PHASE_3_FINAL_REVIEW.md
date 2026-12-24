# CreatorMitra — Phase 3 Final Engineering Review

**Document ID:** `CM-ENG-005`  
**Phase:** Phase 3 Verification Gate *(Read-Only Engineering Audit prior to Phase 4)*  
**Primary References:** [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md), [`SECURITY.md`](./SECURITY.md), [`TEST_PLAN.md`](./TEST_PLAN.md), [`ARCHITECTURE.md`](../03-architecture/ARCHITECTURE.md), [`DEPLOYMENT.md`](../06-deployment/DEPLOYMENT.md)  
**Audit Scope:** Strictly read-only inspection of live containers, database, dependency trees, configuration, and tests. Zero application code, migrations, or dependencies were modified.

---

## 1. Passed Checks

- **Docker Compose Stack & Healthchecks:** All 4 containers running and **`healthy`**:
  - `creatormitra-postgres` (`postgres:16-alpine`, `User=`, `Health=healthy`)
  - `creatormitra-redis` (`redis:7-alpine`, `User=`, `Health=healthy`, `PING -> PONG`)
  - `creatormitra-backend` (`creatormitra-backend`, non-root `uid=100(appuser) gid=101(appgroup)`, `Health=healthy`)
  - `creatormitra-frontend` (`creatormitra-frontend`, non-root `uid=1001(nextjs) gid=65533(nogroup)`, `Health=healthy`)
- **Live HTTP & Dependency Connectivity Probes:**
  - `GET http://localhost:8000/api/v1/health` → HTTP `200`
  - `GET http://localhost:8000/api/v1/health/ready` → HTTP `200`, `{"status":"ready","checks":{"database":"ok","redis":"ok"}}`
  - `GET http://localhost:3000` → HTTP `200`
- **Alembic Baseline Parity:** `alembic current` → `0001_foundation_baseline (head)`, `alembic check` → `No new upgrade operations detected.`
- **Backend Quality Gates (Phase 3 verification):** `ruff check app tests` passed, `mypy app tests` passed (`30` files, `0` issues), `pytest -v` passed (`7/7` tests).
- **Frontend Quality Gates (Phase 3 verification):** `next lint` (`0` warnings/errors), `tsc --noEmit` (`0` errors), `vitest run` (`4/4` tests), `next build` passed.
- **Secret Hygiene:** No `.env` files, API keys, or raw datasets tracked in Git; `redact_sensitive_fields` in [`logging.py`](../../backend/app/core/logging.py) scrubs password/token/secret/cookie keys; centralized exception handler hides unhandled tracebacks.

---

## 2. Failed Checks & Gaps Found

- **`npm audit` Failed Zero-Vulnerability Check:** Reported **8 vulnerabilities** (`4` moderate, `2` high, `2` critical) across frontend dependencies (detailed in Section 3).
- **Database Schema Gap vs. `DATABASE_SCHEMA.md` (Expected for Phase 3 Scope, Blocking for Phase 4):** Only the Alembic internal `alembic_version` table exists in PostgreSQL. **None of the 16 documented MVP entities** (`users`, `user_roles`, `social_accounts`, `oauth_tokens`, `data_sources`, `data_import_jobs`, `creator_profiles`, `media`, `media_insights`, `media_performance_history`, `audience_insights`, `analysis_reports`, `ai_recommendations`, `content_ideas`, `ai_usage_logs`, `mcp_audit_logs`) have ORM models or database tables yet.
- **Refresh Token Table Missing in `DATABASE_SCHEMA.md`:** `SECURITY.md` (`AD-005`) and `API_SPEC.md` (`POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`) require rotating opaque refresh tokens with revocation, but `DATABASE_SCHEMA.md` does not yet define a `user_sessions` / `refresh_tokens` entity.
- **Missing Real-DB & Auth/E2E Tests:** All 7 backend tests mock DB/Redis (`sqlite+aiosqlite` + `AsyncMock`); zero real PostgreSQL integration tests, zero RBAC/tenant-isolation tests, and zero Playwright E2E/responsive tests exist yet.

---

## 3. Dependency Security Audit (`frontend/` — `npm audit`)

Observed from `npm audit --json` and `npm ls` (`17` prod, `438` dev, `494` total packages):

| Package | Installed Version | Direct vs. Transitive | Dependency Path | Severity | Advisory ID(s) & Summary | Patched / Fix Available |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| **`vitest`** | `2.1.9` | **Direct (`devDependency`)** | `vitest@2.1.9` | **Critical** | `GHSA-5xrq-8626-4rwp` (Vitest UI RCE when listening), `GHSA-82fw-gwwq-j7x9`, plus transitive chain | `vitest@5.1.2` (`isSemVerMajor: true`) |
| **`tinypool`** | `1.1.1` | Transitive (`dev`) | `vitest@2.1.9 -> tinypool@1.1.1` | **Critical** | `GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr` (Prototype Pollution to RCE) | Fixed via `vitest@5.1.2` (`tinypool >= 2.1.2`) |
| **`postcss`** *(nested)* | `8.4.31` *(nested under `next`)* | Transitive (**prod build**) | `next@15.5.29 -> postcss@8.4.31` *(root `postcss@8.5.35` is already patched)* | **High** | `GHSA-6g55-p6wh-862q`, `GHSA-r28c-9q8g-f849` (sourceMappingURL path traversal), `GHSA-qx2v-qp2m-jg93`, `GHSA-fxqj-rqcc-2cmp` | `next@16.5.1` (`isSemVerMajor: true`) |
| **`vite`** | `5.4.21` | Transitive (`dev`) | `vitest@2.1.9 -> vite@5.4.21` | **High** | `GHSA-587h-7wmj-h5pm` (Windows `launch-editor`), `GHSA-4w7w-66w2-5vf9`, `GHSA-v6wh-96g9-6wx3`, `GHSA-698v-4r3x-3vcv`, `GHSA-r825-w8mm-5pxw`, `GHSA-9jrq-w75r-8gcw`, `GHSA-rq7h-c2jc-7f22`, `GHSA-fx2h-pf6j-xcff` | Fixed via `vitest@5.1.2` (`vite > 6.4.3`) |
| **`@vitest/mocker`** | `2.1.9` | Transitive (`dev`) | `vitest@2.1.9 -> @vitest/mocker@2.1.9` | **Moderate** | `GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8` | Fixed via `vitest@5.1.2` |
| **`esbuild`** | `0.21.5` | Transitive (`dev`) | `vitest@2.1.9 -> vite@5.4.21 -> esbuild@0.21.5` | **Moderate** | `GHSA-67mh-4wv8-2f99` (dev server CORS bypass) | Fixed via `vitest@5.1.2` (`esbuild > 0.24.2`) |
| **`vite-node`** | `2.1.9` | Transitive (`dev`) | `vitest@2.1.9 -> vite-node@2.1.9` | **Moderate** | Transitive via `vite` | Fixed via `vitest@5.1.2` |
| **`next`** | `15.5.29` | **Direct (`dependencies`)** | `next@15.5.29` | **Moderate** | Transitive via nested `postcss@8.4.31` | `next@16.5.1` (`isSemVerMajor: true`) |

### Safe Remediation Plan (No Automatic Major Upgrades Performed)
1. **Immediate Safe Dev Fix (Zero Production Risk):** Upgrade `vitest` (`devDependency` only) in a controlled PR and verify `npm test` passes (eliminates **6 of 8** vulnerabilities including both `critical` and one `high`). Never run Vitest UI bound to public interfaces (`--ui --host`).
2. **Next.js Nested `postcss` Handling:** Note that root `postcss@8.5.35` (used by Tailwind/Autoprefixer) is already patched, while `next@15.5.29` bundles a private `node_modules/next/node_modules/postcss@8.4.31` used only at CSS build time (not exposed in the standalone runtime server). Evaluate upgrading `next` + `eslint-config-next` to `16.x` intentionally in a dedicated PR (testing `eslint`, `next build`, and SSR/RSC compatibility), rather than running `npm audit fix --force`.

---

## 4. Database Schema Verification (Live PostgreSQL vs. `DATABASE_SCHEMA.md`)

- **Live Tables (`public` schema):** **1 table only** — `alembic_version` (`8192 bytes`, column `version_num = '0001_foundation_baseline'`).
- **Live Constraints & Indexes:**
  - `alembic_version_pkc` (`PRIMARY KEY` + `UNIQUE INDEX` on `version_num`), `2200_16389_1_not_null` (`CHECK`).
  - Zero domain primary keys, foreign keys, unique constraints, or indexes exist yet in PostgreSQL.
- **ORM Model Registration (`backend/app/models/`):**
  - Only abstract SQLAlchemy mixins exist in [`base.py`](../../backend/app/models/base.py) (`UUIDPrimaryKeyMixin`, `TimestampMixin`, `OwnerScopedMixin`, `ProvenanceMixin`).
  - `migrations/env.py` imports `app.models.base`, so `Base.metadata.tables` is currently empty.
- **Discrepancy Summary:** All **16 documented MVP entities** in [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md) are **unimplemented** in ORM models and PostgreSQL (consistent with Phase 3 Strict Scope Restrictions, which prohibited domain logic before Phase 4).

---

## 5. Authentication Foundation Review

| Control | Current Codebase State | Findings & Gaps |
| :--- | :--- | :--- |
| **Cookie Settings** | `frontend/src/lib/api-client.ts` sends `credentials: "include"`. Backend sets **no cookies** yet. | Ready on frontend; backend cookie attributes (`HttpOnly`, `Secure`, `SameSite=Lax/None`, `Domain`) are not yet configured in `Settings`. |
| **CORS Configuration** | `backend/app/main.py` configures `CORSMiddleware` with `allow_origins=settings.cors_origins_list`, `allow_credentials=True`, `allow_methods=["*"]`, `allow_headers=["*"]`. | Wildcard `allow_methods=["*"]` and `allow_headers=["*"]` combined with `allow_credentials=True` is overly permissive and should be restricted to explicit methods (`GET, POST, PUT, PATCH, DELETE, OPTIONS`) and headers before Auth implementation. |
| **CSRF Strategy** | Documented in `SECURITY.md` (`AD-005`). **Not implemented** in backend middleware. | Must be implemented alongside cookie-based Auth/Refresh endpoints. |
| **JWT Configuration** | **Not configured** in `backend/app/core/config.py` or `.env.example` (`PyJWT` is only present transitively via `redis`). | Needs `JWT_SIGNING_KEY`, `JWT_ALGORITHM`, access/refresh TTL settings before Auth implementation. |
| **Secret Management** | `.env` gitignored; `.env.example` uses dev placeholders; `logging.py` redacts secret keys. | `docker-compose.yml` contains inline fallback `creatormitra` DB password when `.env` is absent; acceptable for local dev only—must enforce non-default required secrets when `APP_ENV != "development"`. |
| **Password Security Readiness** | No hashing library (`argon2-cffi` or `bcrypt`) is listed in `backend/requirements.txt` yet. | Add `argon2-cffi` (per `SECURITY.md` `Argon2id`) before implementing `users` signup/login. |
| **Refresh Token Rotation Design** | Endpoint `POST /api/v1/auth/refresh` is specified in `API_SPEC.md`, **but no `user_sessions` / `refresh_tokens` table exists in `DATABASE_SCHEMA.md`**. | Add `user_sessions` (token hash, family ID, `expires_at`, `revoked_at`, `replaced_by_id`) to `DATABASE_SCHEMA.md` before Auth migration. |

---

## 6. Docker & Runtime Review

- **Containers & Health:** All 4 containers (`postgres`, `redis`, `backend`, `frontend`) are `Up` and `healthy`.
- **Connectivity:** `postgres` accepts connections (`creatormitra`/`creatormitra`); `redis` responds `PONG`; backend `/api/v1/health/ready` verifies both live (`200`).
- **Privileges:** `backend` (`appuser`) and `frontend` (`nextjs`) run as non-root users.
- **Environment Handling:** Verified `creatormitra-backend` receives `APP_ENV`, `APP_DEBUG`, `LOG_LEVEL`, `CORS_ORIGINS`, `DATABASE_URL`, and `REDIS_URL` via Compose env without baking `.env` into Docker images (`.dockerignore` active).
- **Runtime Caveats Observed:**
  1. `frontend/Dockerfile` bakes `NEXT_PUBLIC_API_BASE_URL` at Docker build time (`ARG`), meaning changing the API URL for staging/production requires rebuilding or runtime env injection.
  2. Host Windows port `5432` has an existing local listener (`PID 7648`), causing native host connections to `localhost:5432` to collide unless `POSTGRES_PORT=5433` is used (`LOCAL_DEV.md`).
  3. `postgres` and `redis` Docker containers run as their official upstream default users (standard for official Alpine images) without resource limits (`mem_limit` / `cpus`) in dev Compose.

---

## 7. Testing Review

- **Existing Coverage:**
  - Backend (`7` tests in `backend/tests/`): `Settings` defaults/validation (`2`), log redaction + centralized error envelope/no traceback leak (`2`), `/health` + `/health/ready` (`3`, with `check_database_health` and `check_redis_health` mocked via `AsyncMock`).
  - Frontend (`4` tests in `frontend/tests/api-client.test.ts`): `getPublicEnv` (`2`) and `apiClient` mocked `fetch` (`2`).
- **Missing Tests & Untested Security-Critical Behavior:**
  1. **Real PostgreSQL / Redis Integration Tests:** Zero Pytest tests currently execute against real PostgreSQL/Alembic or real Redis (readiness probe DB/Redis calls are mocked in Pytest; real connectivity was verified via live HTTP curl against Docker).
  2. **Authentication, RBAC & Tenant Isolation Tests:** Not testable yet because `users`, `user_roles`, session cookies, CSRF validation, and `owner_user_id` queries are not implemented yet.
  3. **End-to-End & Responsive Browser Tests:** No Playwright tests verifying rendered DOM, keyboard navigation, WCAG 2.1 AA contrast, or `320px`–`1920px` responsiveness exist yet.
  4. **CORS / Security Header Tests:** No automated tests asserting allowed origins, restricted methods/headers, or security headers (`HSTS`, `X-Content-Type-Options`, `CSP`).

---

## 8. Technical Risks & Recommended Fixes

| Priority | Risk / Issue | Recommended Fix | Target Timing |
| :---: | :--- | :--- | :--- |
| **High** | Missing `user_sessions` / `refresh_tokens` table in `DATABASE_SCHEMA.md` blocks secure refresh token rotation (`AD-005`). | Update `DATABASE_SCHEMA.md` to add `user_sessions` before writing Auth migrations. | Pre-Auth / Phase 3-Auth |
| **High** | `CORSMiddleware` allows `allow_methods=["*"]` and `allow_headers=["*"]` with `allow_credentials=True`; no CSRF middleware or `APP_ENV != development` secret guard yet. | Restrict CORS methods/headers explicitly, enforce non-default secrets outside dev, and implement CSRF validation when Auth is added. | Before Auth Routes |
| **Medium** | 6 `vitest` dev-tree advisories (incl. `tinypool` critical) and 2 `next` -> nested `postcss@8.4.31` advisories. | Upgrade `vitest` devDependency intentionally (`5.x`) and schedule controlled Next.js `16.x` evaluation PR (avoid `npm audit fix --force`). | Maintenance PR |
| **Medium** | No automated real-DB Pytest integration job or Playwright E2E/responsive suite yet. | Add `pytest` PostgreSQL integration fixture + Playwright responsive (`320px`–`1920px`) & accessibility checks in CI before feature rollout. | Phase 4 / Auth |
| **Low** | Local Windows host port `5432` collision (`PID 7648`) for native runs. | Keep running via Docker network (`creatormitra-backend`) or set `POSTGRES_PORT=5433` in local `.env`. | Local Dev |

---

## 9. Phase 4 Readiness Verdict

**VERDICT: CONDITIONAL GO (Ready for Auth/Core Schema & Ingestion Planning; Fix Auth-Preconditions Before Domain Feature Coding)**

- **Foundation Layer (`Phase 3` Scope):** **PASSED.** Modular Monolith layout, Docker Compose (`postgres`, `redis`, `backend`, `frontend`), Alembic baseline (`0001_foundation_baseline`), structured logging with redaction, centralized error envelope, `DD-001` light-first frontend tokens, and baseline unit tests are verified and working.
- **Important Sequencing Clarification:** Because Phase 3 strictly excluded Auth and domain models, **0 of the 16 MVP database tables exist yet**. Before implementing **Data Collection Engine (Phase 4)** or **Authentication (Blueprint Phase 3)**, we must:
  1. Finalize `user_sessions` in `DATABASE_SCHEMA.md` and tighten CORS/secret guards in `backend/app/main.py` & `config.py`.
  2. Implement the core **Auth + Core Schema Alembic migrations** (`users`, `user_roles`, `user_sessions`, `data_sources`, `data_import_jobs`, `creator_profiles`, `media`, `media_insights`, `media_performance_history`) with real PostgreSQL integration & tenant-isolation tests.
