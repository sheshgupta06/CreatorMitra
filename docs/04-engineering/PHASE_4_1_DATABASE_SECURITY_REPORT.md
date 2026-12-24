# CreatorMitra — Phase 4.1 Database Security Foundation & Runtime Role Preparation Report

**Document ID:** `CM-ENG-009`  
**Phase:** Phase 4.1 — Database Security Foundation & Runtime Role Preparation *(Read-Only Verification & Specification)*  
**Primary References:** [`DECISIONS.md`](../03-architecture/DECISIONS.md) (`AD-013`, `AD-014`, `AD-015`), [`SECURITY.md`](./SECURITY.md), [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md), [`ARCHITECTURE.md`](../03-architecture/ARCHITECTURE.md), [`INSTAGRAM_AUTH_ARCHITECTURE.md`](../07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md), [`AUTH_IMPLEMENTATION_PLAN.md`](./AUTH_IMPLEMENTATION_PLAN.md), [`API_SPEC.md`](../03-architecture/API_SPEC.md), [`CURRENT_STATE.md`](./CURRENT_STATE.md)  
**Status:** Complete — Ready for Owner Review Before Phase 4.2 Execution  

---

## Status Classification Matrix

| Category | Exact Scope |
| :--- | :--- |
| **Implemented (Prior Phases Verified in Repo)** | [`config.py`](../../backend/app/core/config.py), [`session.py`](../../backend/app/database/session.py), [`migrations/env.py`](../../backend/migrations/env.py), [`0001_foundation_baseline.py`](../../backend/migrations/versions/0001_foundation_baseline.py), [`0002_core_auth_and_ingestion_foundation.py`](../../backend/migrations/versions/0002_core_auth_and_ingestion_foundation.py), [`core.py`](../../backend/app/models/core.py), [`security.py`](../../backend/app/core/security.py), [`session_service.py`](../../backend/app/modules/auth/session_service.py), [`logging.py`](../../backend/app/core/logging.py), [`api-client.ts`](../../frontend/src/lib/api-client.ts); Stage 3B Supabase RLS lockdown (`0002`, `6` tables locked down). |
| **Documented (Phase 4.1 Specifications)** | Dedicated `creatormitra_app` (`NOBYPASSRLS`) SQL specification; transaction-local `app.current_user_id` RLS policies; narrow `SECURITY DEFINER` pre-auth functions; Single Super Admin (`ADMIN_IG_USER_IDS` + `uq_user_roles_single_admin`); Single-Origin Edge Proxy (`app.creatormitra.com`); Supabase custom-role routing preflight plan; Phase 4.2 security test plan; updated 8 architecture/engineering docs. |
| **Tested (Phase 4.1 Verified)** | Read-only live Supabase preflight probe (identity, role attributes, asyncpg `TLSv1.3`, `6` owned/RLS-enabled tables, `0` public policies, `set_config(..., true)` rollback reset behavior); local `ruff` (`0` errors), `mypy` (`36` files clean), `pytest` (`12 passed, 2 failed, 5 skipped`), frontend ESLint, `tsc`, and `vitest` (`4 passed`); Markdown relative link validation (`BROKEN_LINKS=0`). |
| **Not Tested (Prohibited / Deferred to Phase 4.2+)** | Creating `creatormitra_app` on Supabase; Supavisor routing with `creatormitra_app.<project_ref>`; `TO creatormitra_app` RLS policy enforcement & `SECURITY DEFINER` pre-auth SQL functions; migration `0003`; Next.js `/api/v1/*` proxy runtime; live Meta Development Mode OAuth callback (`UD-12`). |
| **Requires Owner Approval Before Phase 4.2** | Executing the Section 3 & Section 4 SQL on Supabase, setting `DIRECT_DATABASE_URL` vs. `DATABASE_URL` (`creatormitra_app`), authorizing migration `0003`, and confirming whether `UserRole` retains `'creator'` (as normal user role) + `'admin'` (single Super Admin) vs. renaming enum values. |

---

## 1. Repository Inspection Findings

Actual inspection of `D:\CreatorMitra` uncovered several concrete differences and gaps relative to earlier baseline assumptions:

1. **Corrected Paths:** Database session/engine logic lives at [`backend/app/database/session.py`](../../backend/app/database/session.py) and Alembic resides at [`backend/migrations/env.py`](../../backend/migrations/env.py) (not `app/db/session.py` or `app/migrations/env.py`).
2. **Legacy `users` Schema (`0002` / `core.py`):** [`core.py`](../../backend/app/models/core.py) and [`0002_core_auth_and_ingestion_foundation.py`](../../backend/migrations/versions/0002_core_auth_and_ingestion_foundation.py) still define `users.email NOT NULL`, `password_hash`, `google_sub`, `is_email_verified`, and `ck_users_valid_auth_provider` (`'email'`, `'google'`). `social_accounts`, `oauth_tokens`, and `data_deletion_requests` do not exist yet.
3. **`UserRole` Values vs. `AD-015` Wording:** `UserRole` enforces `CHECK (role IN ('creator', 'admin'))` and existing tests ([`test_user_isolation.py`](../../backend/tests/test_user_isolation.py)) assign `"creator"` as the standard role. There is no `uq_user_roles_single_admin` database uniqueness constraint yet, and [`API_SPEC.md`](../03-architecture/API_SPEC.md) previously listed a `PATCH /api/v1/admin/users/{id}/role` route (now removed per `AD-015`).
4. **No Tenant Context Helper in `session.py`:** `get_db()` yields `AsyncSessionLocal()` directly with default pooled connections and does **not** set `app.current_user_id`.
5. **Security & Config Gaps (`security.py`, `session_service.py`, `config.py`, `logging.py`):**
   - [`security.py`](../../backend/app/core/security.py): `verify_csrf_request()` validates `Origin`/`Referer` only when present (does not fail closed when both are absent); `get_current_principal()` does not verify `users.is_active`/`deleted_at`; `require_role("admin")` dependency is absent.
   - [`session_service.py`](../../backend/app/modules/auth/session_service.py): Lacks `revoke_all_user_sessions(user_id, reason)`.
   - [`logging.py`](../../backend/app/core/logging.py): `SENSITIVE_KEYS` does not yet list `"signed_request"` or OAuth `"code"`.
   - [`config.py`](../../backend/app/core/config.py): Lacks `META_*`, `OAUTH_TOKEN_ENCRYPTION_KEY*`, and `ADMIN_IG_USER_IDS`.
6. **Frontend Proxy Gap (`next.config.ts`, `frontend/.env.example`, `docker-compose.yml`, `api-client.ts`):**
   - [`next.config.ts`](../../frontend/next.config.ts) contains only `reactStrictMode: true` and `output: "standalone"` (no `/api/v1/*` proxy rewrite).
   - [`frontend/.env.example`](../../frontend/.env.example) and [`docker-compose.yml`](../../docker-compose.yml) still default `NEXT_PUBLIC_API_BASE_URL` to cross-origin `http://localhost:8000/api/v1`.
   - [`api-client.ts`](../../frontend/src/lib/api-client.ts) sends `credentials: "include"` but lacks `X-CSRF-Token` header injection and single-flight `401 -> /auth/refresh` retry.
7. **Test Environment Sensitivity (`test_config.py`):** Because `backend/.env` now specifies `DATABASE_SSL_MODE=require`, `Settings()` in `tests/test_config.py` reads `backend/.env` unless initialized with `_env_file=None`, causing 2 unit assertions expecting `disable` to fail during local `pytest`.
8. **Live Supabase Config Split Missing (`backend/.env`):** Safe inspection showed `DATABASE_URL` uses `pooler.supabase.com:5432` (`ssl_mode=require`, `username_uses_dot_project_ref_format=True`), **while `direct_url_set=False`** — `DIRECT_DATABASE_URL` must be configured separately for `postgres` before `DATABASE_URL` switches to `creatormitra_app`.

---

## 2. Approved Architecture Decisions (`AD-013`, `AD-014`, `AD-015`)

Recorded as **Approved** in [`DECISIONS.md`](../03-architecture/DECISIONS.md#L71-L115):
- **`AD-013` (Option B):** Dedicated `creatormitra_app` (`NOBYPASSRLS`) runtime role for FastAPI + RLS tenant isolation; `postgres` reserved strictly for migrations and DB admin via `DIRECT_DATABASE_URL`; Stage 3B lockdown preserved.
- **`AD-014`:** Single-Origin Edge Proxy on `https://app.creatormitra.com` (production) and Next.js `/api/v1/*` proxy locally; host-only `SameSite=Lax`, `HttpOnly`, `Secure` cookies.
- **`AD-015`:** Exactly one Super Admin (the project owner) authenticated via verified Meta Instagram `ig_user_id` (`ADMIN_IG_USER_IDS`), backed by `uq_user_roles_single_admin`; all testers, developers, and public users receive the standard user role (`creator`); zero public admin registration or promotion endpoints.

---

## 3. Runtime Role SQL Specification *(NOT Executed)*

Executed in Phase 4.2 by `postgres` (`rolsuper=false`, `rolcreaterole=true`, `rolcreatedb=true`, `rolbypassrls=true` — verified owner of all 6 `public` tables):

```sql
-- 1. Create dedicated non-privileged runtime role (replace password via secret manager)
CREATE ROLE creatormitra_app WITH
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS
    PASSWORD '<STRONG_GENERATED_SECRET>';

-- 2. Schema privilege (USAGE only; never CREATE)
GRANT USAGE ON SCHEMA public TO creatormitra_app;

-- 3. Minimum necessary DML on application tables (explicitly excluding public.alembic_version)
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
    public.users,
    public.user_roles,
    public.user_sessions,
    public.data_sources,
    public.data_import_jobs
TO creatormitra_app;

-- Explicitly deny runtime read/write access to Alembic migration state
REVOKE ALL ON TABLE public.alembic_version FROM creatormitra_app;

-- 4. Minimum sequence permissions (defensive; zero DDL/CREATE)
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO creatormitra_app;

-- Note: When migration 0003 creates social_accounts, oauth_tokens, and data_deletion_requests,
-- grant SELECT, INSERT, UPDATE, DELETE on those 3 tables to creatormitra_app (alongside
-- inline ALTER TABLE ... ENABLE ROW LEVEL SECURITY per REV-04).
```

**Ownership & Privilege Boundaries:**
- `postgres` retains sole ownership of all `public` tables, executes Alembic migrations (`DIRECT_DATABASE_URL`), and never runs FastAPI application queries after cutover.
- `creatormitra_app` holds **zero** `CREATE`, `ALTER`, `DROP`, `TRUNCATE`, `TRIGGER`, `REFERENCES`, or `BYPASSRLS` privileges, does not own any table, and cannot touch `public.alembic_version`.
- `PUBLIC`, `anon`, `authenticated`, `service_role`, and `authenticator` remain completely revoked per Stage 3B (`0` public schema/table privileges, `0` permissive policies).

---

## 4. RLS Policy & Pre-Authentication Access Design *(NOT Executed)*

### 4.1 Empirical Empty-String Finding (Verified PostgreSQL 17.12)
In the read-only Supabase preflight probe, calling `SELECT set_config('app.current_user_id', '00000000-...', true)` inside a transaction set the GUC cleanly inside the transaction, and rolling back reset `current_setting('app.current_user_id', true)` to empty string `''` (not `NULL`). Therefore **every** RLS policy MUST guard against `''` using:
`NULLIF(current_setting('app.current_user_id', true), '')::uuid`
so unset or post-transaction contexts evaluate to `NULL` (`FALSE`, fail-closed) instead of raising `22P02 invalid input syntax for type uuid`.

### 4.2 Tenant-Scoped Policies (`TO creatormitra_app` ONLY)

`PUBLIC`, `anon`, `authenticated`, and `service_role` receive **no policies** (Stage 3B default-deny preserved):

```sql
-- Users: read/update/soft-delete own record only (creation via pre-auth SECURITY DEFINER fn)
CREATE POLICY users_owner_select ON public.users
    FOR SELECT TO creatormitra_app
    USING (id = NULLIF(current_setting('app.current_user_id', true), '')::uuid);

CREATE POLICY users_owner_update ON public.users
    FOR UPDATE TO creatormitra_app
    USING (id = NULLIF(current_setting('app.current_user_id', true), '')::uuid)
    WITH CHECK (id = NULLIF(current_setting('app.current_user_id', true), '')::uuid);

CREATE POLICY users_owner_delete ON public.users
    FOR DELETE TO creatormitra_app
    USING (id = NULLIF(current_setting('app.current_user_id', true), '')::uuid);

-- User Roles: read-only for own user_id (zero client/runtime INSERT/UPDATE/DELETE policies)
CREATE POLICY user_roles_owner_select ON public.user_roles
    FOR SELECT TO creatormitra_app
    USING (user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid);

-- User Sessions: strict own-user scope for rotation (post-auth), /logout, /logout-all
CREATE POLICY user_sessions_owner_all ON public.user_sessions
    FOR ALL TO creatormitra_app
    USING (user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid)
    WITH CHECK (user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid);

-- Data Import Jobs: strict owner_user_id isolation (read + write CHECK)
CREATE POLICY data_import_jobs_owner_all ON public.data_import_jobs
    FOR ALL TO creatormitra_app
    USING (owner_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid)
    WITH CHECK (owner_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid);

-- Data Sources: verified/catalog SELECT only (no runtime mutation by standard users)
CREATE POLICY data_sources_verified_read ON public.data_sources
    FOR SELECT TO creatormitra_app
    USING (audit_status = 'verified');

-- Planned 0003 Tables:
-- social_accounts: owner_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
-- oauth_tokens: EXISTS (SELECT 1 FROM public.social_accounts sa
--   WHERE sa.id = oauth_tokens.social_account_id
--     AND sa.owner_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid)
-- data_deletion_requests: zero direct table SELECT/INSERT/UPDATE/DELETE policies for creatormitra_app
--   (accessed exclusively via SECURITY DEFINER pre-auth/deletion functions below)
```

### 4.3 Explicit Pre-Authentication & Webhook Isolation (`SECURITY DEFINER` Pattern)
To prevent broad `USING (true)` policies on `users`, `user_sessions`, `social_accounts`, `oauth_tokens`, or `data_deletion_requests`, the 4 unauthenticated flows operate solely through narrow, parameterized PostgreSQL `SECURITY DEFINER` functions owned by `postgres` (`SET search_path = pg_catalog, public`, `REVOKE ALL FROM PUBLIC, anon, authenticated, service_role`, `GRANT EXECUTE TO creatormitra_app`):

1. **Instagram OAuth Callback (`resolve_or_provision_instagram_user(...)`):** Runs only after Meta token/eligibility verification; looks up `(platform='instagram', ig_user_id)`, creates `users` + `user_roles` (`'admin'` iff server-verified `ADMIN_IG_USER_IDS` matches, guarded by `uq_user_roles_single_admin`, else `'creator'`) + `social_accounts` + `oauth_tokens` or updates returning active user, and returns `(user_id, role)`. FastAPI then calls `set_config('app.current_user_id', user_id, true)` in the same transaction to create `user_sessions` under normal RLS.
2. **Refresh Token Flow (`rotate_refresh_session_by_hash(p_token_hash, p_new_hash, p_new_expires_at)`):** Looks up the single session matching exact 64-char `SHA-256` `refresh_token_hash`, enforces `users.is_active` and `deleted_at IS NULL`, handles `token_family_id` reuse revocation if `revoked_at IS NOT NULL`, or atomically rotates and returns `(user_id, role, session_id, token_family_id, expires_at)` without exposing any session list to unauthenticated callers.
3. **Meta Deauthorization Webhook (`handle_meta_deauthorize(p_ig_user_id)`):** Executed strictly after HMAC-SHA256 `signed_request` verification; resolves `(platform='instagram', ig_user_id)`, sets `social_accounts.connection_status = 'revoked'`, revokes `oauth_tokens`, and revokes all active `user_sessions` (`meta_deauthorize`).
4. **Meta Data-Deletion Webhook & Status Lookup (`handle_meta_data_deletion(p_ig_user_id, p_ig_user_id_hash, p_confirmation_code)` + `get_data_deletion_status(p_confirmation_code)`):** Inserts/updates non-PII `data_deletion_requests`, cascade-deletes matching user rows if present, and returns only `{confirmation_code, status, requested_at, completed_at}` by exact `confirmation_code` match.

---

## 5. Transaction-Scoped Tenant Isolation Design

1. **Principal Verification First:** Authenticated endpoints resolve `AuthenticatedPrincipal(user_id, role)` strictly from signed `cm_access_token` JWT via `get_current_principal()` — payload `owner_user_id` overrides are rejected (`ConfigDict(extra="forbid")`).
2. **Transaction-Local DB Binding:** Inside FastAPI's authenticated session dependency (`get_authenticated_db`), SQLAlchemy opens an explicit transaction and runs `SELECT set_config('app.current_user_id', :uid, true)` (`is_local = true`).
3. **Zero Pool Leakage:** Because `set_config(..., is_local=true)` applies strictly to the current transaction, `COMMIT` or `ROLLBACK` resets `app.current_user_id` before returning the connection to SQLAlchemy's queue or Supavisor's Session Pooler. Persistent session-level `SET` is strictly prohibited.
4. **Defense in Depth:** FastAPI repositories retain explicit `.where(Model.owner_user_id == owner_user_id)` filtering and `enforce_resource_owner()` alongside PostgreSQL `NOBYPASSRLS` RLS enforcement (`AD-013`).

---

## 6. Single Super Admin Design (`AD-015` — Zero Code Implemented in Phase 4.1)

- **Configuration Allowlist:** `ADMIN_IG_USER_IDS` in backend configuration accepts **at most one** canonical Meta `ig_user_id` (startup validation fails closed if >1 ID is supplied; omitted value defaults to **zero** admin promotions; never hardcoded in source).
- **Verified OAuth-Time Assignment Only:** During server-side Instagram OAuth callback, `ig_user_id` is obtained from Meta's verified token exchange / `/me` response and compared via `hmac.compare_digest`. Only an exact match to the single `ADMIN_IG_USER_IDS` identity receives `admin` (guarded by `is_active` and `deleted_at IS NULL`); **every other account** — Meta App Testers, Meta App Developers not matching the single owner ID, and future public users — receives strictly `'creator'`.
- **PostgreSQL Enforced Uniqueness (`0003`):**
  ```sql
  CREATE UNIQUE INDEX uq_user_roles_single_admin
  ON public.user_roles (role)
  WHERE role = 'admin';
  ```
- **No Promotion Surface:** Zero frontend role selection, zero public admin signup, zero `/admin/*/role` promotion endpoints (`PATCH /api/v1/admin/users/{id}/role` removed from [`API_SPEC.md`](../03-architecture/API_SPEC.md#L97)).

---

## 7. Cookie & Single-Origin Edge Proxy Design (`AD-014`)

- **Production Origin (`https://app.creatormitra.com`):** Next.js App Router / Edge Proxy routes `/api/v1/*` internally to FastAPI, forwarding `Cookie`, `Origin`, `Referer`, `X-CSRF-Token`, `X-Request-ID`, and `Set-Cookie`.
- **Local Development Flow:** Frontend sets `NEXT_PUBLIC_API_BASE_URL=/api/v1` and `next.config.ts` rewrites `/api/v1/:path*` -> `${BACKEND_INTERNAL_ORIGIN}/api/v1/:path*` (`http://127.0.0.1:8000` or `http://backend:8000`) over local `mkcert` HTTPS (`https://localhost:3000`); public HTTPS tunnel (`ngrok`/Cloudflare Tunnel) is used solely when testing live Meta webhooks.
- **Host-Only Cookie Profile:** All auth cookies omit `Domain` (host-only), enforce `SameSite=Lax`, and set `Secure=true` in HTTPS/prod:
  - `cm_access_token` (`HttpOnly`, `Path=/`, `15m`)
  - `cm_refresh_token` (`HttpOnly`, `Path=/api/v1/auth`, `14d`, rotating SHA-256 hash + reuse family revocation)
  - `cm_csrf_token` (`HttpOnly=False`, `Path=/`, echoed in `X-CSRF-Token`)
  - `cm_oauth_state` (`HttpOnly`, `Path=/api/v1/auth/instagram`, `600s` nonce bound to Redis `state`)
- **Strict Guards & Single-Flight Refresh:** `verify_csrf_request()` rejects (`403`) any cookie-authenticated mutation missing both `Origin` and `Referer`, or failing `CORS_ORIGINS` / `hmac.compare_digest` CSRF matching. Frontend `apiRequest` attaches `X-CSRF-Token` on mutations and serializes concurrent `401` retries behind a single shared `refreshPromise` so concurrent requests never double-spend a refresh token into `SESSION_REUSE_DETECTED`.

---

## 8. Supabase Runtime Role Preflight & Custom-Role Verification Plan

### 8.1 Observed Preflight State (Read-Only Live Probe)
- **URL Configuration (`CONFIG`):** `postgresql+asyncpg` targeting `pooler.supabase.com:5432`, `DATABASE_SSL_MODE=require`, `DATABASE_USE_TRANSACTION_POOLER=false`, `username_uses_dot_project_ref_format=True`, **`direct_url_set=False`** (`DIRECT_DATABASE_URL` not yet set in `backend/.env`).
- **Database Identity & TLS (`DB_PROBE` / `CLIENT_TLS`):** Connected to `PostgreSQL 17.12` (`database='postgres'`, `current_user='postgres'`, `session_user='postgres'`), client-to-Supavisor socket verified `TLSv1.3` (`TLS_AES_256_GCM_SHA384`), `creatormitra_app_exists=False`, `alembic_rev='0002_core_auth_and_ingestion'`, `6` `public` tables owned by `postgres` with `rowsecurity=True` and `0` permissive policies.
- **Note on `pg_stat_ssl`:** `pg_stat_ssl` reports `ssl=False` for the internal Supavisor-to-Postgres server hop even when client-to-Supavisor transport is `TLSv1.3`; TLS must be confirmed via client socket `ssl_object` or Direct Connection (`db.<ref>.supabase.co:5432`).
- **Supavisor Custom-Role Format Requirement:** Session Pooler usernames currently require `<role>.<project_ref>`. Custom Postgres role login via Supavisor as `creatormitra_app.<project_ref>` **cannot be verified until `creatormitra_app` is created in Phase 4.2** *(explicitly unverified until Phase 4.2)*.

### 8.2 Read-Only Verification Commands *(Run After Phase 4.2 Provisioning)*

```bash
# Step A (Before Role Switch): Verify current direct/migrations URL is distinct from runtime URL
python -c "from app.core.config import Settings; s=Settings(); assert s.direct_database_url is not None"
```

```sql
-- Step B (Executed via read-only connection as creatormitra_app.<project_ref> AFTER Phase 4.2 role creation):
SELECT current_user, session_user, current_database();
SELECT rolsuper, rolcreaterole, rolcreatedb, rolbypassrls FROM pg_roles WHERE rolname = 'creatormitra_app';
SELECT table_schema, table_name, privilege_type
FROM information_schema.role_table_grants
WHERE grantee = 'creatormitra_app'
ORDER BY table_name, privilege_type;
-- Negative verification (expect empty set / FALSE on alembic_version):
SELECT has_table_privilege('creatormitra_app', 'public.alembic_version', 'SELECT');
```

---

## 9. Phase 4.2 Security Test Plan

All tests target isolated local PostgreSQL `creatormitra_test` (with `TEST_DATABASE_URL` and direct `creatormitra_app` test role) before Supabase rollout:
1. **Runtime Role Privilege Boundaries:** Connect as `creatormitra_app`; verify `SELECT` on `public.alembic_version`, `CREATE TABLE`, `ALTER TABLE`, and `TRUNCATE` fail with PostgreSQL `42501` (`insufficient_privilege`). Verify `postgres` (`DIRECT_DATABASE_URL`) still runs Alembic `upgrade`/`downgrade`/`check`.
2. **Cross-User Data Access Denial (RLS Enforced):** Seed User A and User B rows; open transaction with `set_config('app.current_user_id', user_b_id, true)` as `creatormitra_app`; verify `SELECT`/`UPDATE`/`DELETE` on User A's `users`, `user_sessions`, `data_import_jobs`, `social_accounts`, `oauth_tokens` return `0` rows / fail RLS `WITH CHECK` when attempting cross-owner `INSERT`.
3. **Missing Tenant Context Denial:** Query tenant tables as `creatormitra_app` without `set_config` -> verify `0` rows returned and `INSERT` rejected (`42501`), without casting errors (`NULLIF(..., '')::uuid`).
4. **Transaction Rollback & Connection Pool Leakage:** Set `app.current_user_id = user_a_id` inside TX 1 and commit/rollback; reuse the exact same pooled connection in TX 2 without setting `app.current_user_id` -> verify `current_setting('app.current_user_id', true)` is `''` and User A rows are invisible.
5. **Pre-Auth Function & Webhook Isolation:** Verify unauthenticated direct `SELECT` on `users`/`oauth_tokens`/`data_deletion_requests` as `creatormitra_app` is denied, while parameterized `SECURITY DEFINER` helpers resolve exact single-user callback/refresh/`signed_request` deletion flows and `PUBLIC`/`anon`/`authenticated`/`service_role` hold zero execute/table privileges.
6. **Single Super Admin Enforcement:** Verify OAuth callback with owner `ig_user_id` receives `'admin'`; verify Meta Tester/Developer & public accounts receive `'creator'`; attempt second `'admin'` insert in `user_roles` -> assert `IntegrityError` (`uq_user_roles_single_admin`); verify >1 ID in `ADMIN_IG_USER_IDS` raises startup `ValidationError`; verify normal user gets `403` on admin routes.

---

## 10. Files Changed in Phase 4.1 (Documentation Only)

- Updated [`docs/03-architecture/DECISIONS.md`](file:///d:/CreatorMitra/docs/03-architecture/DECISIONS.md) (`AD-013`, `AD-014`, `AD-015` approved)
- Updated [`docs/04-engineering/SECURITY.md`](file:///d:/CreatorMitra/docs/04-engineering/SECURITY.md)
- Updated [`docs/03-architecture/DATABASE_SCHEMA.md`](file:///d:/CreatorMitra/docs/03-architecture/DATABASE_SCHEMA.md)
- Updated [`docs/03-architecture/ARCHITECTURE.md`](file:///d:/CreatorMitra/docs/03-architecture/ARCHITECTURE.md)
- Updated [`docs/07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md`](file:///d:/CreatorMitra/docs/07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md)
- Updated [`docs/04-engineering/AUTH_IMPLEMENTATION_PLAN.md`](file:///d:/CreatorMitra/docs/04-engineering/AUTH_IMPLEMENTATION_PLAN.md)
- Updated [`docs/03-architecture/API_SPEC.md`](file:///d:/CreatorMitra/docs/03-architecture/API_SPEC.md)
- Updated [`docs/04-engineering/CURRENT_STATE.md`](file:///d:/CreatorMitra/docs/04-engineering/CURRENT_STATE.md)
- Created [`docs/04-engineering/PHASE_4_1_DATABASE_SECURITY_REPORT.md`](file:///d:/CreatorMitra/docs/04-engineering/PHASE_4_1_DATABASE_SECURITY_REPORT.md)

*(Zero Python, TypeScript, Alembic, Docker, `.env`, or Supabase objects were created or modified.)*

---

## 11. Tests & Probes Executed and Results

| Check / Suite | Command Scope | Outcome | Notes |
| :--- | :--- | :--- | :--- |
| **Supabase Read-Only Preflight** | Asyncpg + SQLAlchemy probe against Supabase Session Pooler (`:5432`) | **PASS** | `PostgreSQL 17.12`, `postgres`, `TLSv1.3` (`TLS_AES_256_GCM_SHA384`), `6` RLS-locked tables, `0` public policies, `alembic_rev='0002_core_auth_and_ingestion'`, `creatormitra_app_exists=False`, `direct_url_set=False`, `set_config` rollback resets to `''`. |
| **Backend `pytest -q`** | `backend/` (`backend/.env` present, `TEST_DATABASE_URL` unset) | **12 passed, 2 failed, 5 skipped** | 2 config unit tests failed because `Settings()` loaded `DATABASE_SSL_MODE=require` from `backend/.env`; 5 DB integration tests skipped because `TEST_DATABASE_URL` was not exported in default shell. |
| **Backend `ruff check .`** | `backend/` | **PASS** | `All checks passed!` |
| **Backend `mypy app tests`** | `backend/` | **PASS** | `Success: no issues found in 36 source files` |
| **Frontend `lint` / `typecheck` / `test`** | `frontend/` | **PASS** | ESLint `0` errors/warnings, `tsc --noEmit` clean, Vitest `4 passed (4)` (`tests/api-client.test.ts`). |
| **Markdown Link Integrity** | All 9 touched docs | **PASS** | `BROKEN_LINKS=0` |

---

## 12. Remaining Blockers

1. **Owner Authorization Required for Phase 4.2 Execution:** `creatormitra_app` creation, `GRANT`/`REVOKE`, `TO creatormitra_app` RLS policies, pre-auth `SECURITY DEFINER` SQL functions, and migration `0003` are all unexecuted by design.
2. **Supavisor Custom-Role Routing Unverified:** Connecting as `creatormitra_app.<project_ref>` via Supabase Session Pooler cannot be confirmed until `creatormitra_app` exists.
3. **`DIRECT_DATABASE_URL` Split Required in Local `.env`:** `backend/.env` currently sets only `DATABASE_URL` (`postgres.<project_ref>`). Before switching `DATABASE_URL` to `creatormitra_app.<project_ref>`, `DIRECT_DATABASE_URL` must be set to the `postgres` migrations URL.
4. **Canonical `ig_user_id` Check (`UD-12`) & Meta App Review:** Meta Development Mode Tester verification and Production App Review remain external dependencies.
5. **Pre-Existing Minor Defects Logged (Untouched in 4.1):** `test_config.py` reading `backend/.env` (`_env_file=None` fix in Phase 4.2) and tracked `next@15.5.29` / `postcss@8.4.31` build advisory.

---

## 13. Exact Next Steps for Phase 4.2 *(Awaiting Explicit Approval)*

1. **Configure Split Database Env (`DIRECT_DATABASE_URL` vs. `DATABASE_URL`):** Keep `postgres` in `DIRECT_DATABASE_URL` (Session Pooler `:5432` on IPv4 hosts or Direct `:5432`) and prepare `DATABASE_URL` target for `creatormitra_app`.
2. **Provision `creatormitra_app` (`NOBYPASSRLS`) on Supabase & `creatormitra_test`:** Execute Section 3 role creation and minimum grants SQL as `postgres` (with owner approval).
3. **Run Read-Only Supavisor Preflight for `creatormitra_app`:** Verify `creatormitra_app.<project_ref>` connects over TLS, lacks DDL/`alembic_version` access, and honors `NOBYPASSRLS`.
4. **Implement Migration `0003_instagram_exclusive_auth` & Runtime RLS Layer:**
   - Update [`core.py`](../../backend/app/models/core.py) (`users`, `UserRole`, `SocialAccount`, `OAuthToken`, `DataDeletionRequest`), create Alembic `0003` with `uq_user_roles_single_admin` and inline `ENABLE ROW LEVEL SECURITY` (`REV-04`), plus Section 4 `TO creatormitra_app` RLS policies and narrow `SECURITY DEFINER` pre-auth functions.
   - Update [`session.py`](../../backend/app/database/session.py) to add `set_config('app.current_user_id', ..., true)` transaction context and fix `tests/test_config.py` `_env_file=None`.
5. **Verify Security Suite on Isolated DB & Hardened Supabase:** Execute all Section 9 tests on `creatormitra_test`, then upgrade Supabase to `0003` and run read-only verification before beginning Phase 4.3 (Instagram OAuth + Single-Origin Proxy implementation).
