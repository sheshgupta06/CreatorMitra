# CreatorMitra — Phase 4.3.0 Instagram OAuth Pre-Implementation Readiness Audit

**Document ID:** `CM-ENG-017`  
**Audit Date:** `2026-12-13`  
**Phase:** Phase 4.3.0 — Instagram Authentication Pre-Implementation Audit *(Read-Only Architecture & Stage Planning)*  
**Primary References:** [`INSTAGRAM_AUTH_ARCHITECTURE.md`](../07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md), [`INSTAGRAM_AUTH_IMPLEMENTATION_CHECKLIST.md`](../07-meta-integration/INSTAGRAM_AUTH_IMPLEMENTATION_CHECKLIST.md), [`AUTH_IMPLEMENTATION_PLAN.md`](./AUTH_IMPLEMENTATION_PLAN.md), [`API_SPEC.md`](../03-architecture/API_SPEC.md), [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md), [`DECISIONS.md`](../03-architecture/DECISIONS.md) (`AD-011`–`AD-015`), [`PHASE_4_2_1_SECURITY_REMEDIATION_REPORT.md`](./PHASE_4_2_1_SECURITY_REMEDIATION_REPORT.md)

---

## 1. Existing Architecture Findings

Inspection of the full `backend/`, `frontend/`, and root infrastructure confirms a clean Phase 4.2.1 foundation ready for modular OAuth integration, alongside four concrete integration gaps that must be handled in Stages 4.3.1–4.3.9:

| Area | Current Verified State | Pre-4.3 Findings / Gaps Identified |
| :--- | :--- | :--- |
| **Backend API Surface** | [`main.py`](../../backend/app/main.py) wires `CORSMiddleware` (explicit allowlists, `allow_credentials=True`), `X-Request-ID` / `structlog` context middleware, centralized [`AppException`](../../backend/app/core/exceptions.py) JSON envelope, and [`api_v1_router`](../../backend/app/api/v1/router.py) (`/api/v1/health`, `/api/v1/health/ready`). | Zero auth, user, Instagram, or admin routers are mounted yet. [`modules/instagram/__init__.py`](../../backend/app/modules/instagram/__init__.py) and [`modules/admin/__init__.py`](../../backend/app/modules/admin/__init__.py) are empty package stubs. |
| **Backend Auth & Session Core** | [`security.py`](../../backend/app/core/security.py) implements `HS256` JWT creation/decoding, configurable `settings.access_cookie_name` lookup, active DB principal checks (`get_active_principal_and_db`), DB-verified `require_role()`, and fail-closed CSRF (`Origin`/`Referer` + double-submit). [`session_service.py`](../../backend/app/modules/auth/session_service.py) implements `create_session`, `rotate_session`, `revoke_session`, `revoke_all_user_sessions`, and `rotate_session_preauth`. | Missing: Meta API client, `MultiFernet` token vault, Redis single-use OAuth state store, Redis rate limiter, `signed_request` HMAC verifier, and auth/Instagram HTTP routers. |
| **Frontend Proxy & Client (`AD-014`)** | [`next.config.ts`](../../frontend/next.config.ts) (`output: "standalone"`), [`env.ts`](../../frontend/src/lib/env.ts), [`api-client.ts`](../../frontend/src/lib/api-client.ts) (`credentials: "include"` + `ApiClientError`), and DD-001 UI primitives ([`components/ui/`](../../frontend/src/components/ui/index.ts)) are in place. | [`next.config.ts`](../../frontend/next.config.ts) has **no `/api/v1/:path*` proxy rewrite** yet; [`env.ts`](../../frontend/src/lib/env.ts) defaults cross-origin to `http://localhost:8000/api/v1`; [`api-client.ts`](../../frontend/src/lib/api-client.ts) does **not** inject `X-CSRF-Token` or single-flight `401 -> /auth/refresh`; `/login`, `/dashboard`, and `/data-deletion` pages do not exist yet. |
| **Infrastructure & Tooling** | [`docker-compose.yml`](../../docker-compose.yml) runs `postgres:16-alpine` (`:55432`), `redis:7-alpine` (`:6379`), `backend:8000`, and `frontend:3000`. | `backend/.venv` passes `26` backend tests, `ruff`, and `mypy`; **`cryptography` is absent** from both [`requirements.txt`](../../backend/requirements.txt) and `.venv`. |

---

## 2. Reusable Components Inventory

The following existing components are verified complete and should be **reused directly** without duplication:

1. **Configuration & Fail-Closed Production Guards ([`backend/app/core/config.py`](../../backend/app/core/config.py)):**
   `Settings`, `get_settings()`, `jwt_signing_key`, `jwt_algorithm`, `access_token_ttl_minutes` (`15`), `refresh_token_ttl_days` (`14`), `cookie_secure`, `cookie_samesite`, `cookie_domain`, `access_cookie_name` (`"cm_access_token"`), `refresh_cookie_name` (`"cm_refresh_token"`), `csrf_cookie_name` (`"cm_csrf_token"`), `csrf_header_name` (`"X-CSRF-Token"`), `redis_url`, and `validate_production_security`.
2. **Security & RBAC Primitives ([`backend/app/core/security.py`](../../backend/app/core/security.py)):**
   `generate_opaque_token`, `hash_refresh_token` (`SHA-256`), `create_access_token`, `decode_access_token`, `extract_bearer_or_cookie_token`, `get_current_principal`, `verify_active_user_in_db`, `get_active_principal_and_db`, `require_role`, `verify_csrf_request`, and `enforce_resource_owner`.
3. **Structured Error & Log Scrubbing ([`backend/app/core/exceptions.py`](../../backend/app/core/exceptions.py), [`backend/app/core/logging.py`](../../backend/app/core/logging.py)):**
   `AppException` standard envelope (`{ error: { code, message, request_id, details } }`) and `redact_sensitive_fields` (`SENSITIVE_KEYS` + substring redaction for `password`, `secret`, `token`, `signing_key`, `cookie`, plus `signed_request`, `oauth_code`).
4. **Database Session & RLS Helpers ([`backend/app/database/session.py`](../../backend/app/database/session.py)):**
   `set_tenant_context`, `set_deletion_code_context`, `open_tenant_transaction`, `AsyncSessionLocal`, `get_db`, and `check_database_health` bound to `creatormitra_app` (`DATABASE_URL`).
5. **Session Persistence Service ([`backend/app/modules/auth/session_service.py`](../../backend/app/modules/auth/session_service.py)):**
   `SessionService` (`create_session`, `rotate_session`, `revoke_session`, `revoke_all_user_sessions`, `rotate_session_preauth`).
6. **ORM Entities ([`backend/app/models/core.py`](../../backend/app/models/core.py)):**
   `User`, `UserRole`, `UserSession`, `DataSource`, `DataImportJob`, `SocialAccount`, `OAuthToken`, `DataDeletionRequest`.
7. **Redis Connection Pattern ([`backend/app/api/v1/health.py`](../../backend/app/api/v1/health.py)):**
   `redis.asyncio.from_url` with bounded socket timeouts.
8. **Frontend Design System & Base API Client ([`frontend/src/components/ui/`](../../frontend/src/components/ui/index.ts), [`frontend/src/lib/api-client.ts`](../../frontend/src/lib/api-client.ts)):**
   `Button`, `Card`, `Badge`, `BrandLogo`, `EmptyState`, and `apiRequest<T>` error-envelope parsing.

---

## 3. Database Readiness (`0003_instagram_auth_foundation`)

Verified against [`backend/app/models/core.py`](../../backend/app/models/core.py) and live Supabase migration [`0003_instagram_auth_foundation.py`](../../backend/migrations/versions/0003_instagram_auth_foundation.py):

### 3.1 Schema, Constraints & Ownership Rules

| Table | Verified Columns & Key Constraints | Relationships / Cascades | Runtime Role (`creatormitra_app`) & RLS Scope |
| :--- | :--- | :--- | :--- |
| **`users`** | `id` (`UUID` PK), `email` (`VARCHAR(320)`, `NULL`, partial unique index `ix_users_email_non_null`), `auth_provider` (`CHECK auth_provider = 'instagram'`), `is_active` (`BOOL NOT NULL`), `deleted_at` (`TIMESTAMPTZ`), timestamps | `1:N` -> `user_roles`, `user_sessions`, `social_accounts`, `data_import_jobs` (`ON DELETE CASCADE`) | `SELECT, UPDATE, DELETE` (`INSERT=False`). Policies: `id = app.current_user_id`. Provisioned solely via `resolve_or_provision_instagram_user`. |
| **`user_roles`** | `id` (`UUID` PK), `user_id` (`FK -> users.id`, indexed), `role` (`CHECK role IN ('user', 'admin')`), `UNIQUE(user_id, role)`, partial unique index **`uq_user_roles_single_admin`** (`WHERE role = 'admin'`), `assigned_at` | `N:1` -> `users` (`ON DELETE CASCADE`) | **`SELECT` ONLY** (`I/U/D=False`). Policy: `user_id = app.current_user_id`. Enforces max 1 Super Admin (`AD-015`). |
| **`user_sessions`** | `id` (`UUID` PK), `user_id` (`FK`), `token_family_id` (`UUID`), `refresh_token_hash` (`VARCHAR(64) UNIQUE`), `replaced_by_session_id` (`FK self ON DELETE SET NULL`), `expires_at`, `revoked_at`, `revoked_reason`, timestamps | `N:1` -> `users` (`ON DELETE CASCADE`) | `ALL` (`S/I/U/D=True`). Policy: `user_id = app.current_user_id`. Unauthenticated refresh uses `rotate_refresh_session_by_hash`. |
| **`social_accounts`** | `id` (`UUID` PK), `owner_user_id` (`FK`, indexed), `platform` (`CHECK platform = 'instagram'`), `ig_user_id` (`VARCHAR(128)`), `username`, `account_type` (`CHECK NULL OR IN ('creator','business','MEDIA_CREATOR','BUSINESS')`), `connection_status` (`CHECK IN ('connected','expired','revoked','disconnected')`), `granted_scopes` (`JSONB`), `last_synced_at`, timestamps; **`UNIQUE(platform, ig_user_id)`** | `N:1` -> `users` (`ON DELETE CASCADE`); `1:1` -> `oauth_tokens` (`ON DELETE CASCADE`) | `ALL` (`S/I/U/D=True`). Policy: `owner_user_id = app.current_user_id`. |
| **`oauth_tokens`** | `id` (`UUID` PK), `social_account_id` (`FK UNIQUE`), `encrypted_access_token` (`TEXT NOT NULL`), `encryption_key_version` (`VARCHAR(32) NOT NULL`), `token_type` (`'bearer'`), `expires_at`, `revoked_at`, timestamps | `1:1` -> `social_accounts` (`ON DELETE CASCADE`) | `ALL` (`S/I/U/D=True`). Policy: `EXISTS` join on `social_accounts.owner_user_id = app.current_user_id`. |
| **`data_deletion_requests`** | `id` (`UUID` PK), `confirmation_code` (`VARCHAR(64) UNIQUE NOT NULL`), `ig_user_id_hash` (`VARCHAR(64) NOT NULL`), `status` (`CHECK IN ('pending','completed','already_deleted')`), `requested_at`, `completed_at`, `created_at` | Standalone non-PII compliance table (**no FK to `users`**) | `SELECT, INSERT, UPDATE` (**`DELETE=False`**). Select/Update policy: `confirmation_code = app.deletion_confirmation_code`. |

### 3.2 Deployed `SECURITY DEFINER` Pre-Auth Functions

All `3` functions are `postgres`-owned, `SET search_path = pg_catalog, public`, with `EXECUTE` restricted exclusively to `creatormitra_app`:
1. `public.resolve_or_provision_instagram_user(p_ig_user_id, p_username, p_account_type, p_granted_scopes, p_encrypted_token, p_key_version, p_expires_at, p_assign_admin_on_create=FALSE)` -> `(out_user_id, out_role, out_is_new_user)`.
2. `public.rotate_refresh_session_by_hash(p_token_hash, p_new_token_hash, p_new_expires_at)` -> `(out_status, out_user_id, out_role, out_session_id, out_token_family_id, out_expires_at)`.
3. `public.handle_meta_deauthorize(p_ig_user_id)` -> `BOOLEAN` (sets `connection_status = 'revoked'`, revokes `oauth_tokens`, and revokes active `user_sessions`).

### 3.3 Critical Database Gap Identified for Stage 4.3.8 (`POST /api/v1/instagram/data-deletion`)

- **Gap:** When Meta invokes `POST /api/v1/instagram/data-deletion` (an unauthenticated webhook sending `signed_request` containing `user_id` = `ig_user_id`), `app.current_user_id` is **unset**. Under `creatormitra_app` (`NOBYPASSRLS`) and `social_accounts_owner_all` RLS, the backend **cannot look up** `owner_user_id` from `public.social_accounts` via standard SQL (`0` rows returned), and `handle_meta_deauthorize` returns only `BOOLEAN`.
- **Contrast with `DELETE /api/v1/me`:** User-initiated `DELETE /api/v1/me` already runs with `app.current_user_id` bound via `get_active_principal_and_db()`, so `DELETE FROM public.users` cascades cleanly under RLS without needing `SECURITY DEFINER`.
- **Required Architectural Resolution before Stage 4.3.8:** Create one narrow `0004` Alembic migration adding a single `postgres`-owned `SECURITY DEFINER` function (`SET search_path = pg_catalog, public`, `EXECUTE` strictly `TO creatormitra_app`), e.g., `public.handle_meta_data_deletion(p_ig_user_id TEXT, p_ig_user_id_hash TEXT, p_confirmation_code TEXT)`, that atomically deletes the matched `users` row (`ON DELETE CASCADE` purging `user_roles`, `user_sessions`, `data_import_jobs`, `social_accounts`, `oauth_tokens`) and inserts/updates the `data_deletion_requests` audit status (`'completed'` or `'already_deleted'`) without exposing PII or returning user IDs.

---

## 4. Missing & Existing Dependencies Audit

Verified via `pip list` on `backend/.venv`, [`backend/requirements.txt`](../../backend/requirements.txt), and [`frontend/package.json`](../../frontend/package.json):

| Side | Package | Status | Purpose in Phase 4.3 |
| :--- | :--- | :---: | :--- |
| **Backend** | **`cryptography`** (recommend `>=44.0.0,<47.0.0`) | **MISSING** *(not in `.venv` or `requirements.txt`)* | Required for `MultiFernet` / `Fernet` symmetric encryption & key rotation in `TokenVaultService` for `oauth_tokens.encrypted_access_token`. |
| **Backend** | `httpx` (`0.29.0`) | Installed | Async Meta Graph/OAuth HTTP client with strict timeouts + `httpx.MockTransport` for offline deterministic unit/integration tests. |
| **Backend** | `redis` (`5.3.1`) | Installed | Async Redis client (`redis.asyncio`) for atomic `GETDEL` single-use OAuth state and sliding/fixed-window rate limiting. |
| **Backend** | `PyJWT` (`2.15.1`), `SQLAlchemy` (`2.0.59`), `asyncpg` (`0.32.0`), `structlog` (`25.5.0`) | Installed | Session JWTs, async DB queries, structured logging redaction. |
| **Frontend** | `next` (`15.1.6`), `react` (`19.0.0`), `lucide-react` (`0.468.0`), `vitest` (`5.1.2`) | Installed | `/api/v1/*` proxy rewrite, CSRF/refresh client, `"Continue with Instagram"` UI, unit tests. *(Optional `@testing-library/react` / Playwright may be added in Stage 4.3.9 if DOM/E2E suites are expanded.)* |

*(Explicitly NOT needed: `argon2-cffi`, `passlib`, password-reset mailers, Google OAuth SDKs, or Supabase Auth SDKs.)*

---

## 5. Official Meta Instagram Login OAuth Design (`developers.facebook.com`)

Verified against official **Meta for Developers — Instagram API with Instagram Login (Business Login for Instagram)** documentation (`developers.facebook.com`):

### 5.1 Official Endpoints, Parameters & API Version

- **Product Path:** **Instagram API with Instagram Login** (no Facebook Page required; legacy Instagram Basic Display API is end-of-life).
- **Eligible Accounts:** Instagram **Professional** accounts (**Creator** `MEDIA_CREATOR` / `creator` and **Business** `BUSINESS` / `business`) only.
- **Current Meta Graph Version:** **`v27.0`** (released November 4, 2026; configured via `META_API_VERSION`, defaulting to `"v27.0"`).
- **Mandatory & Analytics Scopes:**
  - `instagram_business_basic` *(mandatory for login, identity, username, account type, and basic media)*
  - `instagram_business_manage_insights` *(analytics/insights; graceful partial-grant degradation if declined by user)*

| Step | Official Endpoint & Method | Required Parameters & Notes |
| :---: | :--- | :--- |
| **1. Authorize** | `GET https://www.instagram.com/oauth/authorize` | `client_id={META_APP_ID}`, `redirect_uri={META_REDIRECT_URI}` (exact byte-for-byte dashboard match), `response_type=code`, `scope=instagram_business_basic,instagram_business_manage_insights`, `state={opaque_state}`. |
| **2. Short-Lived Exchange** | `POST https://api.instagram.com/oauth/access_token` | `application/x-www-form-urlencoded`: `client_id`, `client_secret`, `grant_type=authorization_code`, `redirect_uri`, `code` *(strip trailing `#_` if appended)*. Returns `{ access_token (~1h), user_id, permissions }`. |
| **3. Long-Lived Exchange** | `GET https://graph.instagram.com/access_token` | `grant_type=ig_exchange_token`, `client_secret={META_APP_SECRET}`, `access_token={short_lived_token}`. Returns `{ access_token (~60d), token_type: "bearer", expires_in }`. |
| **4. Profile & Eligibility Read** | `GET https://graph.instagram.com/{META_API_VERSION}/me` | `fields=id,user_id,username,account_type`, `access_token={long_lived_token}`. **Parser note:** Handle both direct JSON object and `{ "data": [{ ... }] }` array format; prefer `user_id` when present (fallback `id`) after `UD-12` parity verification with `Own Test Account`. |
| **5. Long-Lived Refresh** | `GET https://graph.instagram.com/refresh_access_token` | `grant_type=ig_refresh_token`, `access_token={long_lived_token}`. Requires token age `>= 24h` and not yet expired; extends validity ~60 days. |
| **6. Webhooks (`POST`)** | App Dashboard Callback URLs | `signed_request={base64url_sig}.{base64url_payload}` verified with HMAC-SHA256 (`META_APP_SECRET`). Data deletion must return `200` JSON `{"url": "...", "confirmation_code": "..."}`. |

### 5.2 Start & Callback Behavior

1. **`GET /api/v1/auth/instagram/start?next=...`:**
   - Validate `next` strictly via safe relative path validator (default `/dashboard`; must begin with single `/`, reject `//`, scheme `:`, backslash `\`, whitespace/control chars).
   - Require live Redis connection (**fail closed `503 SERVICE_UNAVAILABLE`** if Redis is unreachable).
   - Enforce IP rate limit (`20` req / `5m`).
   - Generate `state = secrets.token_urlsafe(32)` and `nonce = secrets.token_urlsafe(32)`.
   - Store `cm:oauth:state:{SHA-256(state)}` in Redis as JSON `{ "nonce_hash": SHA-256(nonce), "next_path": safe_next, "created_at": utc_iso }` with **`EX 600`** (600 seconds).
   - Set cookie `cm_oauth_state={nonce}` (`HttpOnly=True`, `Secure=settings.cookie_secure`, `SameSite="lax"`, `Path="/api/v1/auth/instagram"`, `Max-Age=600`).
   - Redirect (`302`) to `https://www.instagram.com/oauth/authorize?...`.
2. **`GET /api/v1/auth/instagram/callback`:**
   - Clear `cm_oauth_state` cookie on **every** exit path (success or failure).
   - If Meta returns `error=...`, redirect cleanly to `/login?error=instagram_cancelled` (for `access_denied`) or `/login?error=instagram_auth_failed` without calling token exchange.
   - Require `state`, `code`, and `cm_oauth_state` cookie; atomically fetch & delete `cm:oauth:state:{SHA-256(state)}` via **`GETDEL`** (reject missing/expired/replayed state -> redirect `/login?error=oauth_state_invalid`; fail closed `503` if Redis is down).
   - Constant-time compare `SHA-256(cm_oauth_state)` against stored `nonce_hash` via `hmac.compare_digest`.
   - Exchange code -> short-lived token -> long-lived token -> `/me` profile -> check `account_type in {"MEDIA_CREATOR", "BUSINESS", "creator", "business"}` (Personal -> `/login?error=professional_account_required` without creating DB records).
   - Check `instagram_business_basic` in granted permissions (from `/oauth/access_token` `permissions` field); gracefully store exact granted scope list in `social_accounts.granted_scopes`.
   - Encrypt long-lived token via `TokenVaultService` (`MultiFernet`), determine single-owner admin eligibility (`ig_user_id == settings.owner_instagram_id`), and invoke `public.resolve_or_provision_instagram_user(...)` as `creatormitra_app`.
   - Under `open_tenant_transaction(AsyncSessionLocal, user_id)`, create fresh `UserSession` via `SessionService.create_session(user_id)`.
   - Mint `cm_access_token` (`HttpOnly`, `15m`, `Path="/"`), `cm_refresh_token` (`HttpOnly`, `14d`, `Path="/api/v1/auth"`), and `cm_csrf_token` (`HttpOnly=False`, `Path="/"`), and `302 Redirect` to validated `next_path`.

---

## 6. Security Threat Model & Controls

| Threat Vector | Mitigation Design | Implementation Verification Target |
| :--- | :--- | :--- |
| **OAuth Login CSRF & State Replay** | Dual-factor binding: Redis atomic `GETDEL` on `SHA-256(state)` (`600s` TTL) + `HttpOnly` `SameSite=Lax` `cm_oauth_state` cookie nonce verified via `hmac.compare_digest`. Fail closed (`503`) if Redis down. | `test_oauth_start_callback.py`: replay blocked, missing cookie blocked, tampered `state` blocked. |
| **Open Redirect via `next` / `next_path`** | Whitelist strict internal paths (`^/[a-zA-Z0-9/_-]*$` excluding `//`, `\`, schemes, `%2f%2f` tricks) both at `/start` and again upon reading from Redis at `/callback`. | Unit tests for `https://evil.com`, `//evil.com`, `/\evil.com`, `%2f%2fevil.com`. |
| **Upstream Token Compromise / Leak** | `MultiFernet` AES-128-CBC + HMAC-SHA256 encryption before PostgreSQL write; active key version tracked in `encryption_key_version`; decrypted strictly in-memory for `MetaInstagramClient`; `InvalidToken` marks account `revoked` safely; Meta tokens never placed in JWT/cookies/API JSON/logs. | `test_token_vault.py`: roundtrip, multi-key rotation, tamper (`InvalidToken`) fail-safe, log scrubbing test (`code`, `signed_request`, ciphertext). |
| **Session Fixation & Refresh Replay** | Fresh `UserSession` + `token_family_id` generated on every OAuth login (`resolve_or_provision` + `create_session`); `rotate_session_preauth` revokes entire `token_family_id` (`reuse_detected`) if a rotated refresh token is re-presented. | Existing + expanded session rotation/reuse tests under `creatormitra_app`. |
| **Post-Login Browser CSRF** | Same-origin Edge Proxy (`AD-014`, host-only `SameSite=Lax` cookies) + `verify_csrf_request` requiring trusted `Origin`/`Referer` + matching `cm_csrf_token` / `X-CSRF-Token` on `/refresh`, `/logout`, `/logout-all`, `/instagram/disconnect`, and `DELETE /me`. | Vitest header injection test + FastAPI CSRF `403`/`200` tests. |
| **Credential Brute-Force / Abuse** | Redis sliding/fixed-window rate limits (`429 RATE_LIMITED` + `Retry-After`) on `/start`, `/callback` (`20/5m` per IP), `/refresh` (`30/5m` per IP), `/deauthorize`, and `/data-deletion` (webhook anti-flood protection for `data_deletion_requests`). | Redis rate-limit integration tests verifying `429` & `Retry-After`. |
| **Meta Webhook Spoofing** | Strict `signed_request` parser: base64url decode (`validate=True` / strict padding check), `algorithm == "HMAC-SHA256"` check, constant-time `hmac.compare_digest` with `META_APP_SECRET`, fail closed `400`/`403` on error. | `test_meta_webhooks.py`: valid HMAC, tampered sig, wrong algo, missing payload. |
| **Privilege Escalation / Multi-Tenant Leak** | `creatormitra_app` (`NOBYPASSRLS`), `uq_user_roles_single_admin`, `resolve_or_provision_instagram_user` never promotes returning users, `require_role()` checks active DB state, `ADMIN_IG_USER_IDS` validated max `1` ID. | Existing + Stage 4.3 auth tests under `creatormitra_app`. |

---

## 7. Configuration & Environment Variable Audit (`Task 5`)

### 7.1 Required Settings Inventory

| Variable | Status in `config.py` | Required Validation / Type | Secret / Redaction Handling |
| :--- | :---: | :--- | :--- |
| **`META_APP_ID`** | Missing | `str | None = None`; non-empty required in `staging`/`production` (and when OAuth start/callback runs) | Non-secret app identifier (keep server-side) |
| **`META_APP_SECRET`** | Missing | `str | None = None`; non-empty, no placeholder markers in `staging`/`production` | Secret — matched by `"secret"` substring in [`logging.py`](../../backend/app/core/logging.py) |
| **`META_REDIRECT_URI`** | Missing | `str | None = None`; valid URL, `https://` mandatory in `staging`/`production` | Config URI |
| **`META_API_VERSION`** | Missing | `str = "v27.0"`; validate regex `^v\d+\.\d+$` | Config version |
| **`META_SCOPES`** | Missing | `str = "instagram_business_basic,instagram_business_manage_insights"`; non-empty | Config scopes |
| **`ADMIN_IG_USER_IDS`** | Missing | `str = ""`; comma-parsed list constrained to **at most `1` numeric ID** (`AD-015`, fail-closed empty by default) | Server config |
| **`REDIS_URL`** | **Present** | `str = "redis://localhost:6379/0"`; prohibit localhost in `staging`/`production` | Masked if password present |
| **`TOKEN_ENCRYPTION_KEYS`** | Missing | `str | None = None` *(comma-separated `version:fernet_key` pairs, e.g., `v1:<key1>,v2:<key2>`, or single valid 32-byte urlsafe base64 Fernet key mapped to active version)*; fail-closed in `staging`/`production` if missing/invalid | Secret — matched by `"token"`/`"key"` rules |
| **`TOKEN_ENCRYPTION_ACTIVE_KEY_VERSION`** | Missing | `str = "v1"`; must match a key present in `TOKEN_ENCRYPTION_KEYS` when keys are configured | Metadata version tag |
| **`DATA_DELETION_HASH_PEPPER`** | Missing | `str | None = None`; `>= 32` chars mandatory in `staging`/`production` for HMAC-SHA256 `ig_user_id_hash` | Secret — matched by `"hash"`/`SENSITIVE_KEYS` (add to `SENSITIVE_KEYS`) |
| **`ACCESS_COOKIE_NAME`** | **Present** | `str = "cm_access_token"` (non-empty validator active) | Cookie name |
| **`REFRESH_COOKIE_NAME`** | **Present** | `str = "cm_refresh_token"` (non-empty validator active) | Cookie name |
| **`COOKIE_SECURE`** | **Present** | `bool = False` (`True` mandatory in `staging`/`production`) | Cookie attribute |
| **`COOKIE_SAMESITE`** | **Present** | `Literal["lax", "strict", "none"] = "lax"` | Cookie attribute |

### 7.2 Environment Key Naming Reconciliation Note

Earlier planning docs (`INSTAGRAM_AUTH_ARCHITECTURE.md`, `AUTH_IMPLEMENTATION_PLAN.md`) referenced `OAUTH_TOKEN_ENCRYPTION_KEY`, `OAUTH_TOKEN_ENCRYPTION_PREVIOUS_KEYS`, and `OAUTH_TOKEN_ENCRYPTION_KEY_VERSION`. Phase 4.3 standardizes directly on **`TOKEN_ENCRYPTION_KEYS`** (versioned key ring matching `MultiFernet` key-ID lookup) and **`TOKEN_ENCRYPTION_ACTIVE_KEY_VERSION`** as authorized in Phase 4.3.0, and documents these exact variable names in [`backend/.env.example`](../../backend/.env.example) without modifying `backend/.env`. *(Also extend `SENSITIVE_KEYS` in [`logging.py`](../../backend/app/core/logging.py) with `"code"`, `"meta_app_secret"`, `"token_encryption_keys"`, and `"data_deletion_hash_pepper"`.)*

---

## 8. Stage 4.3.1–4.3.10 Implementation Breakdown

### Stage 4.3.1 — Dependencies, Config & Logging Hygiene
- **Files to create:** None.
- **Files to modify:** `backend/requirements.txt`, `backend/app/core/config.py`, `backend/app/core/logging.py`, `backend/.env.example`, `backend/tests/test_config.py`, `backend/tests/test_exceptions_and_logging.py`.
- **Dependencies:** Add `cryptography>=44.0.0,<47.0.0`.
- **Database interactions:** None.
- **API endpoints:** None.
- **Security requirements:** Fail-closed `staging`/`production` validators for `META_APP_ID`, `META_APP_SECRET`, `META_REDIRECT_URI` (`https://`), `TOKEN_ENCRYPTION_KEYS` (valid Fernet keys), `TOKEN_ENCRYPTION_ACTIVE_KEY_VERSION` present in key ring, `DATA_DELETION_HASH_PEPPER`, `REDIS_URL` (no localhost), and `ADMIN_IG_USER_IDS` (`<= 1` ID); redact `"code"`, `"signed_request"`, `"token_encryption_keys"`, `"data_deletion_hash_pepper"`.
- **Unit tests:** Key-ring parser validation, invalid Fernet key rejection, >1 admin ID rejection, production startup fail-closed checks, log redaction checks.
- **Integration tests:** None.
- **Acceptance criteria:** `ruff`, `mypy`, and all unit tests pass without reading `.env`.
- **Rollback considerations:** Purely additive config/logging changes; revert edits and uninstall `cryptography` if needed.

### Stage 4.3.2 — `TokenVaultService` (`MultiFernet`) & `signed_request` Verifier
- **Files to create:** `backend/app/modules/auth/token_vault.py`, `backend/app/modules/instagram/crypto.py`, `backend/tests/test_token_vault_and_crypto.py`.
- **Files to modify:** `backend/app/core/logging.py` *(only if extra helpers needed)*.
- **Dependencies:** `cryptography.fernet.Fernet` / `MultiFernet`, stdlib `hmac` / `hashlib` / `base64`.
- **Database interactions:** None directly (produces `(ciphertext, key_version)` and `ig_user_id_hash`).
- **API endpoints:** None.
- **Security requirements:** Ordered `MultiFernet([active_key, *legacy_keys])`; decrypt catches `InvalidToken` without logging ciphertext; `verify_signed_request()` validates exact two-segment `encoded_sig.payload`, `algorithm == "HMAC-SHA256"`, and constant-time HMAC-SHA256; `hash_ig_user_id_for_deletion()` uses HMAC-SHA256 with `DATA_DELETION_HASH_PEPPER`.
- **Unit tests:** Encrypt/decrypt roundtrip, active key rotation (`rotate()`), legacy key decryption, tampered ciphertext (`InvalidToken`), valid/tampered/wrong-algo/malformed `signed_request`.
- **Integration tests:** None.
- **Acceptance criteria:** Zero secret values logged; `100%` coverage of `MultiFernet` rotation and `signed_request` error paths.
- **Rollback considerations:** Delete new files; zero schema or runtime impact.

### Stage 4.3.3 — Redis OAuth State Store, Path Sanitizer & Rate Limiter
- **Files to create:** `backend/app/modules/auth/redis_store.py`, `backend/tests/test_redis_state_and_ratelimit.py`.
- **Files to modify:** None.
- **Dependencies:** `redis.asyncio` (`redis>=5.0.0`).
- **Database interactions:** None.
- **API endpoints:** Dependency primitives for `/start`, `/callback`, `/refresh`, `/deauthorize`, `/data-deletion`.
- **Security requirements:** Atomic `GETDEL` single-use consumption (`cm:oauth:state:{SHA-256(state)}`, `600s` TTL); strict `sanitize_next_path()` rejecting open redirects (`//`, schemes, backslashes, encoded bypasses); fail-closed `503` on Redis outage; sliding/fixed-window rate-limit dependency emitting `429 RATE_LIMITED` + `Retry-After`.
- **Unit tests:** `sanitize_next_path()` edge vectors; state hash/nonce verification logic.
- **Integration tests:** Live `creatormitra-redis` (`localhost:6379`) atomic `GETDEL` replay block, 600s TTL check, rate-limit exhaustion returning `429` + `Retry-After`, and Redis-down `503` fail-closed check.
- **Acceptance criteria:** Replaying consumed `state` always fails; open redirect vectors return default `/dashboard`.
- **Rollback considerations:** Delete `redis_store.py` & test file; no persistent Redis state required beyond 600s TTL keys.

### Stage 4.3.4 — Async Meta Instagram API Client (`MetaInstagramClient`)
- **Files to create:** `backend/app/modules/instagram/client.py`, `backend/app/modules/instagram/schemas.py`, `backend/tests/test_meta_client.py`.
- **Files to modify:** None.
- **Dependencies:** `httpx.AsyncClient` (`0.29.0`).
- **Database interactions:** None.
- **API endpoints:** Outbound HTTPS to Meta (`www.instagram.com/oauth/authorize`, `api.instagram.com/oauth/access_token`, `graph.instagram.com/access_token`, `graph.instagram.com/{version}/me`, `graph.instagram.com/refresh_access_token`).
- **Security requirements:** Bounded connect/read timeouts (`10s`); never log `client_secret`, `code`, or `access_token`; strip trailing `#_` from `code`; reject unsupported/personal `account_type`; handle Meta error code `190` as structured token-revoked signal; handle `/me` single-object & `{"data": [...]}` response envelopes.
- **Unit tests:** `httpx.MockTransport` covering code exchange, `#_` stripping, short->long exchange, `/me` object & `data[]` formats, permission string/list parsing, refresh token eligibility, error `190`, timeout (`502`/`503`), and Personal account rejection.
- **Integration tests:** None (external network blocked/mocked in CI).
- **Acceptance criteria:** Zero real Meta calls in automated tests; structured domain exceptions emitted cleanly.
- **Rollback considerations:** Delete `client.py`, `schemas.py`, and test file.

### Stage 4.3.5 — Instagram OAuth Login & Provisioning Flow (`/start` & `/callback`)
- **Files to create:** `backend/app/modules/auth/oauth_service.py`, `backend/app/api/v1/auth.py`, `backend/app/schemas/auth.py`, `backend/tests/test_instagram_oauth_flow.py`.
- **Files to modify:** `backend/app/api/v1/router.py` (include `auth.router`).
- **Dependencies:** Stages 4.3.1–4.3.4, `SessionService`.
- **Database interactions:** Calls `public.resolve_or_provision_instagram_user(...)` via `creatormitra_app` (`DATABASE_URL`), then opens `open_tenant_transaction(AsyncSessionLocal, user_id)` to create root `UserSession`.
- **API endpoints:**
  - `GET /api/v1/auth/instagram/start` (`302`)
  - `GET /api/v1/auth/instagram/callback` (`302` to `next_path` or `/login?error=...`)
- **Security requirements:** Single-use Redis state + `cm_oauth_state` `HttpOnly` cookie nonce (`hmac.compare_digest`), cleared on all exit paths; `TokenVaultService` encryption before DB persistence; `ADMIN_IG_USER_IDS` server-side match sets `p_assign_admin_on_create`; issue `cm_access_token` (`HttpOnly`), `cm_refresh_token` (`HttpOnly`, `Path=/api/v1/auth`), `cm_csrf_token` (`HttpOnly=False`); reject disabled/deleted users (`ACCOUNT_UNAVAILABLE`).
- **Unit tests:** Mocked Meta transport + Redis/cookie edge cases (`access_denied`, stale state, missing cookie, personal IG rejection).
- **Integration tests:** Full `/start -> /callback` against local `creatormitra_test` (`creatormitra_app`) + `creatormitra-redis` + `httpx.MockTransport`: first-time signup (`user` vs single owner `admin`), returning login (same `users.id`, no second admin, `oauth_tokens` rotated, encrypted != plaintext).
- **Acceptance criteria:** Full OAuth signup/login roundtrip works end-to-end with zero secrets in logs/cookies/responses.
- **Rollback considerations:** Detach `auth.router` from `router.py`; no schema changes modified.

### Stage 4.3.6 — Application Session Lifecycle & User Identity Endpoints
- **Files to create:** `backend/app/api/v1/me.py`, `backend/tests/test_auth_sessions_and_me.py`.
- **Files to modify:** `backend/app/api/v1/auth.py`, `backend/app/api/v1/router.py`, `backend/app/schemas/auth.py`.
- **Dependencies:** `SessionService`, `security.py` (`get_active_principal_and_db`, `verify_csrf_request`).
- **Database interactions:** `SessionService.rotate_session_preauth` (`public.rotate_refresh_session_by_hash`), `SessionService.revoke_session`, `SessionService.revoke_all_user_sessions`, RLS-scoped `SELECT` on `users`/`user_roles`/`social_accounts`, and RLS-scoped cascading `DELETE FROM public.users WHERE id = :uid` under `app.current_user_id`.
- **API endpoints:**
  - `POST /api/v1/auth/refresh` (`200`, `cm_refresh_token` + `verify_csrf_request` + IP rate limit)
  - `POST /api/v1/auth/logout` (`204`, auth + `verify_csrf_request`)
  - `POST /api/v1/auth/logout-all` (`204`, auth + `verify_csrf_request`)
  - `GET /api/v1/me` (`200`, `get_active_principal_and_db`)
  - `DELETE /api/v1/me` (`202` / `204`, `get_active_principal_and_db` + `verify_csrf_request`)
- **Security requirements:** Refresh reuse revokes entire `token_family_id` and clears cookies; cookie clearing sets explicit `path`, `samesite`, `secure`; CSRF/Origin enforced on every mutation; `DELETE /me` cascades all user records and invalidates all tokens/cookies.
- **Unit tests:** Cookie flag verification, schema serialization (never leaks tokens).
- **Integration tests:** Refresh rotation & reuse detection (`401 SESSION_REUSE_DETECTED`), CSRF fail/pass (`403`/`200`), `/logout`, `/logout-all`, `/me`, and `DELETE /me` under `creatormitra_app`.
- **Acceptance criteria:** Re-presenting rotated/logged-out tokens returns `401` and kills token family.
- **Rollback considerations:** Remove added routes/`me.py`; underlying DB/session tables remain clean.

### Stage 4.3.7 — Instagram Status, Disconnect & Proactive Token Refresh
- **Files to create:** `backend/app/modules/instagram/service.py`, `backend/app/api/v1/instagram.py`, `backend/app/schemas/instagram.py`, `backend/tests/test_instagram_management.py`.
- **Files to modify:** `backend/app/api/v1/router.py`.
- **Dependencies:** `MetaInstagramClient`, `TokenVaultService`, `SessionService`.
- **Database interactions:** RLS-scoped `creatormitra_app` queries on `social_accounts`, `oauth_tokens`, and `user_sessions`.
- **API endpoints:**
  - `GET /api/v1/instagram/status` (`200`, `get_active_principal_and_db`)
  - `POST /api/v1/instagram/disconnect` (`200`, `get_active_principal_and_db` + `verify_csrf_request`)
- **Security requirements:** `POST /instagram/disconnect` sets `connection_status='disconnected'`, revokes `oauth_tokens`, revokes all active `user_sessions` (`revoked_reason='instagram_disconnected'`), and clears cookies; proactive refresh helper checks `age >= 24h` & `remaining < 14d`, re-encrypts via active key version, and handles Meta error `190` & `InvalidToken` fail-safely (`connection_status='expired'/'revoked'`).
- **Unit tests:** Proactive refresh eligibility window + `InvalidToken` + error `190` handling.
- **Integration tests:** Status response check (missing `manage_insights` surfaced cleanly), disconnect invalidates sessions (`401`), reconnect restores same `users.id`.
- **Acceptance criteria:** Plaintext Meta token never leaves backend memory or appears in `/instagram/status`.
- **Rollback considerations:** Detach `instagram.router`; zero DDL impact.

### Stage 4.3.8 — Meta Compliance Webhooks & Deletion Status (`0004` Narrow Helper)
- **Files to create:** `backend/migrations/versions/0004_meta_data_deletion_helper.py` *(narrow `SECURITY DEFINER` `public.handle_meta_data_deletion` resolving Section 3.3 RLS gap; execute only upon explicit owner migration approval)*, `backend/tests/test_meta_webhooks.py`.
- **Files to modify:** `backend/app/api/v1/instagram.py`, `backend/app/modules/instagram/service.py`, `backend/app/schemas/instagram.py`.
- **Dependencies:** Stage 4.3.2 (`verify_signed_request`, `hash_ig_user_id_for_deletion`), Stage 4.3.3 (rate limiter), `set_deletion_code_context`.
- **Database interactions:** Calls `public.handle_meta_deauthorize`, calls `public.handle_meta_data_deletion` *(via `0004`)*, and reads `public.data_deletion_requests` via `set_deletion_code_context` (`SECURITY INVOKER` RLS).
- **API endpoints:**
  - `POST /api/v1/instagram/deauthorize` (`200`, Meta `signed_request` + IP rate limit)
  - `POST /api/v1/instagram/data-deletion` (`200 { url, confirmation_code }`, Meta `signed_request` + IP rate limit)
  - `GET /api/v1/instagram/data-deletion/{confirmation_code}` (`200 { confirmation_code, status, requested_at, completed_at }`)
- **Security requirements:** Reject missing/invalid `signed_request` (`400`/`403`) before DB calls; non-PII `ig_user_id_hash`; `GET` status exposes zero PII and returns `404` for unknown confirmation code; `alembic check` passes clean.
- **Unit tests:** `signed_request` form & JSON parsing rejection cases.
- **Integration tests:** End-to-end signed `/deauthorize` revoking account + sessions; signed `/data-deletion` cascading purge + status lookup via `app.deletion_confirmation_code` RLS (`creatormitra_app`); `404` on cross-code probe; rate-limit `429`.
- **Acceptance criteria:** Meta-compliant `{ url, confirmation_code }` contract verified; PII completely purged.
- **Rollback considerations:** `alembic downgrade 0003_instagram_auth_foundation` drops `handle_meta_data_deletion`; detach webhook routes.

### Stage 4.3.9 — Frontend Single-Origin Proxy, Auth Client & UI (`DD-001`)
- **Files to create:** `frontend/src/app/login/page.tsx`, `frontend/src/app/dashboard/page.tsx` *(protected auth shell showing IG account & connect/disconnect status)*, `frontend/src/app/data-deletion/page.tsx`, `frontend/src/lib/auth.ts`, `frontend/tests/api-client.test.ts`, `frontend/tests/login-page.test.ts` *(plus legal stub/policy pages `/privacy`, `/terms` for Meta dashboard URLs)*.
- **Files to modify:** `frontend/next.config.ts` (`/api/v1/:path*` rewrite proxy -> internal FastAPI origin per `AD-014`), `frontend/src/lib/env.ts` (default `/api/v1`), `frontend/src/lib/api-client.ts` (cookie `cm_csrf_token` -> `X-CSRF-Token` on mutations + single-flight `401 -> POST /auth/refresh` retry), `frontend/.env.example`, `frontend/src/app/page.tsx`.
- **Dependencies:** Existing Next.js `15`, React `19`, Vitest `5.1.2`.
- **Database interactions:** None directly (calls proxied FastAPI endpoints).
- **API endpoints Consumed:** `/api/v1/auth/instagram/start`, `/api/v1/auth/refresh`, `/api/v1/auth/logout`, `/api/v1/me`, `/api/v1/instagram/status`, `/api/v1/instagram/disconnect`, `/api/v1/instagram/data-deletion/{code}`.
- **Security requirements:** Render **"Continue with Instagram"** ONLY (zero password inputs, zero Google button); light-first DD-001 tokens; accessible contrast & `320px`–`1920px` layout; clear error banners (`instagram_cancelled`, `professional_account_required`, `oauth_state_invalid`); never store tokens in `localStorage`/`sessionStorage`.
- **Unit tests:** Vitest tests for `api-client.ts` CSRF attachment & single-flight refresh lock; `/login` page component/markup assertions (only Instagram login CTA).
- **Integration tests:** Local Next.js proxy -> FastAPI cookie roundtrip check.
- **Acceptance criteria:** `npm run lint`, `npm run typecheck`, `npm test`, and `npm run build` all pass cleanly.
- **Rollback considerations:** Revert frontend route/proxy files; standalone foundation homepage intact.

### Stage 4.3.10 — Full Automated Verification & Development Mode Meta Gate
- **Files to create:** `docs/04-engineering/PHASE_4_3_COMPLETION_REPORT.md` *(plus any Playwright/E2E verification scripts if added)*.
- **Files to modify:** `docs/07-meta-integration/INSTAGRAM_AUTH_IMPLEMENTATION_CHECKLIST.md` *(mark verified code/dev-mode test items accurately)*.
- **Dependencies:** Local Docker (`creatormitra-postgres`, `creatormitra-redis`), local `mkcert` HTTPS / `ngrok` tunnel for Meta App Dashboard testing.
- **Database interactions:** Isolated `creatormitra_test` (`creatormitra_app` role) full pytest run; optional dev-mode live check strictly with `Own Test Account` (`UD-12` `ig_user_id` parity confirmation).
- **API endpoints:** Complete `/auth/*`, `/me`, `/instagram/*` flow verification.
- **Security requirements:** Confirm zero secret/token leaks across backend & frontend logs; verify `UD-12` `ig_user_id` consistency across `oauth/access_token`, `/me`, and `deauthorize` `signed_request`; confirm non-tester accounts are blocked in Development Mode.
- **Unit & Integration tests:** Full backend `pytest -v`, `ruff`, `mypy`; full frontend `lint`, `typecheck`, `test`, `build`.
- **Acceptance criteria:** Zero failing/skipped security tests; Meta Development Mode tester roundtrip + deauthorize/deletion webhook test verified.
- **Rollback considerations:** Keep Meta App in Development Mode until App Review & public launch prerequisites pass.

---

## 9. Risks & Blockers

1. **Pre-4.3.8 Schema Blocker — Unauthenticated Data Deletion RLS (`High`, Planned in Stage 4.3.8):**
   As analyzed in [Section 3.3](#33-critical-database-gap-identified-for-stage-438-post-apiv1instagramdata-deletion), `creatormitra_app` (`NOBYPASSRLS`) cannot query `social_accounts` when `app.current_user_id` is unset during Meta's `POST /api/v1/instagram/data-deletion` webhook. Solved cleanly by authoring one narrow `0004` migration (`public.handle_meta_data_deletion`) before Stage 4.3.8.
2. **Missing `cryptography` Dependency (`Medium`, Fixed in Stage 4.3.1):**
   Absent from `requirements.txt` and `.venv`; must be installed before Stage 4.3.2.
3. **Meta `ig_user_id` Field Parity & `/me` Response Shape (`UD-12` — `Medium`):**
   Meta `/oauth/access_token` returns app-scoped `user_id`, while `graph.instagram.com/v27.0/me` can return both `id` and `user_id` (and sometimes wraps payloads in `{"data": [...]}`). Stage 4.3.4 parser will handle both envelopes, and Stage 4.3.10 Development Mode testing with `Own Test Account` must verify `ig_user_id` matches `signed_request.user_id` before any production accounts are onboarded.
4. **Local HTTPS & Webhook Reachability (`Operational`):**
   Meta requires HTTPS redirect URIs (`mkcert` proxy for interactive `/login -> /callback`, plus `ngrok`/Cloudflare Tunnel for Meta-initiated `deauthorize`/`data-deletion` webhooks).
5. **External Public Onboarding Remains `NO-GO` (`Meta Gate`):**
   Even after Phase 4.3 code completion, public users cannot authenticate until Meta App Review (`Advanced Access` for `instagram_business_basic` and `instagram_business_manage_insights`), Business Verification (if requested), and public HTTPS legal URLs are live.

---

## 10. Final Recommendation

### Verdict: **GO FOR STAGE 4.3.1 (Sequential Stage Execution `4.3.1` -> `4.3.10`)**

- Existing backend security primitives (`creatormitra_app`, `require_role`, `verify_csrf_request`, `SessionService`, `0003` schema & RLS) and `26/26` verified tests form a solid foundation.
- Execute Stages **4.3.1 through 4.3.7** with zero schema changes first; pause only to get owner authorization before applying the narrow `0004` migration (`handle_meta_data_deletion`) required for Stage **4.3.8**, followed by Frontend Proxy/UI (**4.3.9**) and Development Mode verification (**4.3.10**).

**Stopped at Phase 4.3.0 completion. Zero application files, migrations, or `.env` files modified. Awaiting owner approval to begin Stage 4.3.1.**
