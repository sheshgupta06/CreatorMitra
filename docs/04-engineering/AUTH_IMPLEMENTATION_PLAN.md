# CreatorMitra — Phase 3-AUTH Implementation Plan (Instagram Login Exclusive)

**Document ID:** `CM-ENG-008`  
**Phase:** Phase 3-AUTH Pre-Implementation Plan *(Read-Only Architecture Plan)*  
**Primary References:** [`INSTAGRAM_AUTH_ARCHITECTURE.md`](../07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md), [`DECISIONS.md`](../03-architecture/DECISIONS.md) (`AD-011`, `AD-009`, `AD-010`), [`API_SPEC.md`](../03-architecture/API_SPEC.md), [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md), [`SECURITY.md`](./SECURITY.md), [`CURRENT_STATE.md`](./CURRENT_STATE.md)  
**Scope Rule:** **Instagram Login ("Continue with Instagram") is the sole user-facing authentication method.** Application sessions are custom FastAPI HttpOnly cookies backed by PostgreSQL (`users`, `user_roles`, `user_sessions`, `social_accounts`, `oauth_tokens`). Supabase Auth, email/password, password reset, and Google OAuth are **not** used.

---

## 1. Pre-Implementation Schema & Dependency Deltas

Because Phase 3.1 baseline migration `0002_core_auth_and_ingestion_foundation` was created before the Instagram-exclusive decision (`AD-011`), implementing Phase 3-AUTH requires:

1. **Alembic Migration `0003_instagram_exclusive_auth` (`core.py` + DB — Not Yet Created):**
   - Alter `users`: `ALTER COLUMN email DROP NOT NULL`, replace global email uniqueness with partial unique index `ix_users_email_non_null` (`WHERE email IS NOT NULL`), drop legacy `password_hash`/`google_sub`/`is_email_verified`, set `auth_provider` default to `'instagram'`, and replace `ck_users_valid_auth_provider` with `CHECK (auth_provider = 'instagram')`.
   - Create `social_accounts` (`UNIQUE(platform, ig_user_id)`, `owner_user_id` index, `connection_status` check constraint), `oauth_tokens` (1:1 `social_account_id`, `encrypted_access_token`, `encryption_key_version VARCHAR(32) NOT NULL DEFAULT 'v1'`), and `data_deletion_requests` (`confirmation_code UNIQUE`, `ig_user_id_hash`, `status`, timestamps — no FK to `users`).
   - Embed `ALTER TABLE public.<table_name> ENABLE ROW LEVEL SECURITY;` inline (`REV-04`) for all 3 new tables with zero policies for `PUBLIC`/`anon`/`authenticated`/`service_role`.
2. **Backend Dependencies (`backend/requirements.txt`):**
   - Add `cryptography>=43.0.0` (for `MultiFernet` encryption of `oauth_tokens.encrypted_access_token`).
   - Already present in `backend/requirements.txt` and verified in Phase 4.0: `httpx>=0.27.0,<1.0.0`, `PyJWT>=2.9.0,<3.0.0`, and `redis>=5.0.0,<6.0.0`.
   - **Removed / Not Needed:** `argon2-cffi`, `auth_tokens`, and email provider adapters (`Resend` / `SES` / `Mailpit`) are **no longer required**.
3. **Configuration, Logging & Startup Validation (`backend/app/core/config.py`, `logging.py`):**
   - Add `meta_app_id`, `meta_app_secret`, `meta_redirect_uri`, `meta_scopes` (`instagram_business_basic,instagram_business_manage_insights`), `oauth_token_encryption_key`, `oauth_token_encryption_previous_keys` (optional comma-separated rotation keys), `oauth_token_encryption_key_version` (default `'v1'`), and `admin_ig_user_ids` (single owner `ig_user_id` allowlist per `AD-015`, validated to prohibit >1 ID and defaulting fail-closed to none).
   - Extend `logging.py` sensitive key redaction list with `"signed_request"` and OAuth `"code"`.
   - Enforce fail-closed startup in `staging`/`production` when `META_APP_ID`, `META_APP_SECRET`, `META_REDIRECT_URI` (must be HTTPS), or `OAUTH_TOKEN_ENCRYPTION_KEY` (valid Fernet key format) is missing/placeholder.
4. **Supabase Connection & Planned Runtime Role Separation (Stage 1–3B Verified; `AD-013` Option B Not Yet Executed):**
   - [`config.py`](../../backend/app/core/config.py), [`session.py`](../../backend/app/database/session.py), and [`migrations/env.py`](../../backend/migrations/env.py) already implement SSL (`DATABASE_SSL_MODE=require`), Transaction Pooler `NullPool`/`statement_cache_size=0`, and `DIRECT_DATABASE_URL`; live Supabase `0002` + Stage 3B RLS lockdown are active (`PASS`), **while application-user RLS isolation is not yet active**.
   - Phase 4.2 will provision `creatormitra_app` (`NOBYPASSRLS`, zero DDL, `SELECT` ONLY on `user_roles`/`data_sources`, excluding `alembic_version` — **not yet created**), configure `DIRECT_DATABASE_URL` explicitly for `postgres` Alembic runs, activate transaction-local `set_config('app.current_user_id', ..., true)` in `session.py`, and create `TO creatormitra_app` RLS policies + 3 tightened `SECURITY DEFINER` pre-auth functions (`resolve_or_provision_instagram_user`, `rotate_refresh_session_by_hash`, `handle_meta_deauthorize`) with data deletion handled under `creatormitra_app` RLS (`app.current_user_id`) + `app.deletion_confirmation_code` status RLS.

---

## 2. Detailed Auth Engineering Plan

### 2.1 OAuth Start (`GET /api/v1/auth/instagram/start`)
- Validate optional `next` query param strictly as a safe relative app path (default `/dashboard`).
- Generate cryptographic `state` (`secrets.token_urlsafe(32)`) and `state_nonce` (`secrets.token_urlsafe(32)`).
- Persist `SHA-256(state)` in Redis (`cm:oauth:state:{state_hash}`, JSON `{ "nonce_hash": SHA-256(state_nonce), "next_path": next_path }`, **TTL 600s**).
- Set `cm_oauth_state` cookie (`HttpOnly=True`, `Secure=cookie_secure`, `SameSite="lax"`, `Path="/api/v1/auth/instagram"`, `Max-Age=600`).
- Return `302 Redirect` to `https://www.instagram.com/oauth/authorize` with `client_id`, `redirect_uri`, `response_type=code`, `scope`, and `state`.

### 2.2 OAuth Callback (`GET /api/v1/auth/instagram/callback`)
1. Always clear `cm_oauth_state` cookie on response exit.
2. Handle Meta denial query params (`error`, `error_reason`, `error_description`) safely by redirecting to `/login?error=instagram_cancelled`.
3. Atomically pop `cm:oauth:state:{SHA-256(state)}` from Redis (`GETDEL`) and verify `cm_oauth_state` cookie nonce via `hmac.compare_digest` (reject replay/mismatch cleanly with redirect `/login?error=oauth_state_invalid`).
4. Strip any trailing `#_` from `code`.
5. Exchange `code` for short-lived token (`POST https://api.instagram.com/oauth/access_token`), then exchange for ~60-day long-lived token (`GET https://graph.instagram.com/access_token?grant_type=ig_exchange_token`).
6. Query `GET https://graph.instagram.com/me?fields=id,user_id,username,account_type&access_token=...` (and granted permissions metadata).
7. Enforce **Professional Account Eligibility**: verify `account_type` represents Creator or Business (`MEDIA_CREATOR`, `BUSINESS`, `creator`, `business`). Reject Personal accounts without persisting tokens (`/login?error=professional_account_required`).
8. **First-Time Signup vs. Returning Login (Single DB Transaction):**
   - Look up `social_accounts` by `(platform='instagram', ig_user_id)`.
   - **If not found (First-Time Signup):** insert `User(auth_provider='instagram', email=None, is_active=True)`, `UserRole(role='admin' if ig_user_id matches single ADMIN_IG_USER_IDS owner else 'user')` (`'user'` confirmed for planned migration `0003`; planned `uq_user_roles_single_admin` prevents any second admin), `SocialAccount(...)`, and encrypted `OAuthToken(...)` inside hardened `resolve_or_provision_instagram_user` (`SECURITY DEFINER`). All non-owner Meta App Admin/Developer/Tester accounts and public users receive `'user'` (existing users are never elevated).
   - **If found (Returning Login):** verify `user.is_active == True` and `user.deleted_at IS NULL`; update `username`, `account_type`, `granted_scopes`, set `connection_status='connected'`; upsert `OAuthToken` (`encrypted_access_token`, `expires_at`, `revoked_at=None`).
9. Create `UserSession` via `SessionService.create_session(user.id)`, mint 15-minute access JWT + CSRF token, set auth cookies, and `302 Redirect` to validated `next_path` (`/dashboard`).

### 2.3 Application Session Cookies & Access JWT (`AD-005`, `AD-009`)
- **Access JWT (`cm_access_token`):** `15m` `HS256` signed with `JWT_SIGNING_KEY` (`>= 32` chars), claims `{ sub, role, type: "access", iat, exp }`. Cookie flags: `HttpOnly=True`, `Secure=cookie_secure`, `SameSite=cookie_samesite`, `Path=/`, `Max-Age=900`.
- **Refresh Token (`cm_refresh_token`):** Opaque 32+ byte secret stored exclusively as `SHA-256` hash in `user_sessions`. Cookie flags: `HttpOnly=True`, `Secure=cookie_secure`, `SameSite=cookie_samesite`, `Path=/api/v1/auth`, `Max-Age=1209600`.
- **CSRF Cookie (`cm_csrf_token`):** `HttpOnly=False`, `Secure=cookie_secure`, `SameSite=cookie_samesite`, `Path=/`, echoed by frontend JS in `X-CSRF-Token`.

### 2.4 Refresh Rotation & Reuse Detection (`POST /api/v1/auth/refresh`)
- Enforce `verify_csrf_request` (`Origin`/`Referer` check + `cm_csrf_token` == `X-CSRF-Token`).
- Delegate to `SessionService.rotate_session(raw_refresh_token)`:
  - Valid unrevoked, unexpired token rotates to successor inside same `token_family_id`.
  - Presenting an already rotated/revoked token revokes the entire `token_family_id` (`revoked_reason='reuse_detected'`), clears cookies, returns `401 SESSION_REUSE_DETECTED`.
  - Verify linked `User` remains `is_active` and `deleted_at IS NULL`.

### 2.5 Logout, Disconnect, Security Guards & Account Deletion
- `POST /api/v1/auth/logout`: Requires authenticated session + strict `verify_csrf_request`; revokes current session (`revoked_reason='logout'`) and clears auth cookies (`204`).
- `POST /api/v1/auth/logout-all`: Requires authenticated session + strict `verify_csrf_request`; invokes new `SessionService.revoke_all_user_sessions(user_id, reason='logout_all')` and clears auth cookies (`204`).
- **Hardening Existing Guards (`security.py`):** Require valid `Origin`/`Referer` on browser cookie mutations in `verify_csrf_request()`, add `require_role("admin")` dependency, and enforce `users.is_active` / `deleted_at` checks on `/refresh`, Instagram callback, and sensitive mutations (`DELETE /me`).
- **Durable Deletion Tracking (`data_deletion_requests`):** Persist non-PII deletion confirmation codes in PostgreSQL (`data_deletion_requests`) to back `GET /api/v1/instagram/data-deletion/{confirmation_code}`.
- `POST /api/v1/instagram/disconnect`: Requires authenticated session + `verify_csrf_request`; halts `meta_sync`, revokes/clears `oauth_tokens`, marks `social_accounts.connection_status='disconnected'`, revokes all active `user_sessions` (`revoked_reason='instagram_disconnected'`), and clears cookies (`200`).
- `POST /api/v1/instagram/deauthorize`: Meta server-to-server `signed_request` (`HMAC-SHA256` with `META_APP_SECRET`); marks `connection_status='revoked'`, revokes `oauth_tokens`, and revokes active `user_sessions` (`revoked_reason='meta_deauthorize'`).
- `POST /api/v1/instagram/data-deletion` & `DELETE /api/v1/me`: Purge user-owned analytics/media/tokens/sessions/user record (with Meta returning `{ url, confirmation_code }` and status lookup `GET /api/v1/instagram/data-deletion/{confirmation_code}`).

### 2.6 Encrypted Token Storage & Proactive Refresh (`oauth_tokens`)
- Implement `TokenVaultService` wrapping `MultiFernet([primary, *previous])` initialized from `OAUTH_TOKEN_ENCRYPTION_KEY` + optional `OAUTH_TOKEN_ENCRYPTION_PREVIOUS_KEYS`, persisting `OAUTH_TOKEN_ENCRYPTION_KEY_VERSION` (`'v1'`, etc.) in `oauth_tokens.encryption_key_version` and supporting `rotate()` without plain-text persistence.
- Handle `InvalidToken` decryption failures fail-safely: never log ciphertext/tokens; mark `social_accounts.connection_status='revoked'`, set `oauth_tokens.revoked_at=NOW()`, and surface a "Reconnect Instagram" state.
- Never serialize decrypted tokens into API DTOs, Pydantic responses, JWTs, or structured logs.
- Add proactive refresh helper calling `GET https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token` when token age `>= 24h` and remaining TTL `< 14 days`. Mark `connection_status='expired'`/`'revoked'` cleanly on Meta error code `190`.

### 2.7 Single-Origin Edge Proxy, CSRF, CORS & Frontend Integration (`AD-014`, `AD-010`)
- Configure Next.js [`next.config.ts`](../../frontend/next.config.ts) `rewrites()` and edge proxy (`https://app.creatormitra.com` in production; `https://localhost:3000` locally via `mkcert`) so `/api/v1/*` proxies to FastAPI on the same origin, with `NEXT_PUBLIC_API_BASE_URL=/api/v1` (host-only `SameSite=Lax` cookies; `COOKIE_DOMAIN` unset).
- Update [`frontend/src/lib/api-client.ts`](../../frontend/src/lib/api-client.ts) to attach `X-CSRF-Token` from `cm_csrf_token` cookie on non-GET cookie mutations alongside `credentials: "include"`, and implement a module-level single-flight refresh lock so concurrent `401` responses trigger at most one `POST /api/v1/auth/refresh` call.
- Replace `/login` / `/signup` UI with a clean CreatorMitra screen featuring **"Continue with Instagram"** (`GET /api/v1/auth/instagram/start`), Creator/Business eligibility note, and safe error-query banners (no email/password form, no Google button).

### 2.8 Redis-Backed Rate Limiting
- Implement Redis sliding/fixed-window rate-limit dependency returning `429 RATE_LIMITED` (`ErrorEnvelope`) with `Retry-After`.
- Initial thresholds (`UD-04`):
  - `/api/v1/auth/instagram/start` & `/callback`: `20` requests / `5 min` per `IP`
  - `/api/v1/auth/refresh`: `30` requests / `5 min` per `IP`
  - `/api/v1/instagram/sync`: `5` requests / `15 min` per `user_id`

---

## 3. Authentication & Authorization Test Plan

All auth & security tests run automatically before Phase 3-AUTH sign-off:
1. **PostgreSQL + Redis Integration Tests (`creatormitra_test`, Mocked Meta HTTP Transport):**
   - `/auth/instagram/start` creates Redis `state` + `cm_oauth_state` cookie and redirects cleanly to `www.instagram.com/oauth/authorize`.
   - Callback rejects missing/expired/replayed `state` or missing `cm_oauth_state` cookie (Login CSRF protection).
   - Callback rejects Personal IG accounts without creating `User` or `OAuthToken`.
   - First-time Creator/Business login atomically creates `users`, `user_roles('creator')`, `social_accounts`, encrypted `oauth_tokens` (verified ciphertext != plaintext in DB), and `user_sessions`.
   - Returning login resolves the **same** `users.id` without duplicating rows and rotates `oauth_tokens`.
   - Cookie flags (`HttpOnly`, `SameSite`, `Path`), `GET /api/v1/me`, `POST /api/v1/auth/refresh` rotation, and reuse attack revoking entire `token_family_id`.
   - `POST /api/v1/auth/logout`, `/logout-all`, `POST /api/v1/instagram/disconnect`, signed `POST /api/v1/instagram/deauthorize`, `POST /api/v1/instagram/data-deletion`, and `DELETE /api/v1/me`.
2. **Security & Isolation Tests:**
   - Valid & tampered `signed_request` HMAC verification.
   - `403` on missing/mismatched `X-CSRF-Token` or disallowed `Origin`.
   - `429` on Redis rate-limit threshold breach.
   - `401` on expired/tampered access JWT; `403` when `creator` calls `admin`-only endpoint.
   - Cross-user `owner_user_id` isolation across `social_accounts` and `user_sessions`.
3. **Frontend Tests:**
   - Vitest tests for `api-client.ts` automatic `X-CSRF-Token` injection and `401 -> /refresh` retry.
   - Component/Playwright tests confirming `/login` renders **only** "Continue with Instagram" (zero email/password/Google elements), displays safe error banners, and passes `320px`–`1920px` responsiveness (`AC-UX-04`).

---

## 4. Approved Architecture Baselines & Pre-4.2 Gates

1. **`AD-013` (Approved — Option B, Planned for Phase 4.2 / Not Yet Executed):** Provision `creatormitra_app` (`NOBYPASSRLS`, `SELECT`-only on `user_roles`/`data_sources`), configure separate `DIRECT_DATABASE_URL` (`postgres`) vs. `DATABASE_URL` (`creatormitra_app.<project_ref>`), verify custom-role routing via Supavisor Session Pooler (`Phase 4.2`), and add `TO creatormitra_app` RLS policies + 3 tightened `SECURITY DEFINER` pre-auth functions before implementing OAuth endpoints.
2. **`AD-014` (Approved):** Single-Origin Edge Proxy (`https://app.creatormitra.com` in prod; relative `/api/v1` Next.js proxy locally over `mkcert` HTTPS, plus HTTPS tunnel solely for Meta webhooks).
3. **`AD-015` (Approved — Single Super Admin + `'user'` Role Confirmed for `0003`):** Single Super Admin (`ADMIN_IG_USER_IDS` server allowlist + planned DB partial unique index `uq_user_roles_single_admin`); zero public registration/promotion endpoints; all non-owner Meta App Admin/Developer/Tester accounts and public users receive `'user'` in planned migration `0003` (`0002`/`core.py` remain unchanged until `0003` executes).
4. **Live Meta Verification (`UD-12` — Pre-4.3 Check) & Public Onboarding Status:** Confirm canonical `ig_user_id` parity across `oauth/access_token`, `/me` (`id` vs `user_id`), and `deauthorize` `signed_request` using an Admin/Tester Professional IG account in Development Mode. External public onboarding remains **NO-GO** until Meta App Review (Advanced Access) and legal URLs are live.
