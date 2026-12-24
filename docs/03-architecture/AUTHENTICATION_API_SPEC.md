# CreatorMitra — Authentication & Instagram Connection API Specification (`CM-ARC-006`)

**Document ID:** `CM-ARC-006`  
**Updated:** `2026-12-14` *(Security Remediated per Milestone 2A Audit `CM-ENG-027`)*  
**Status:** Security-Reconciled Auth Contract *(Option 1 Blueprint Restoration — Pending Owner Execution Approval)*  
**Prefix & Envelope Standard:** Inherits `/api/v1`, JSON content types, and standard `{ "error": { "code", "message", "request_id", "details" } }` envelope from [`API_SPEC.md`](../03-architecture/API_SPEC.md).

---

## 1. Security & Cookie Architecture Summary

1. **CreatorMitra Platform Cookies (Host-Only over Single-Origin Edge Proxy `AD-014`):**
   - `cm_access_token`: Signed JWT (`15m`, `HS256`, `HttpOnly=True`, `SameSite=Lax`, `Path=/`). Claims `{ sub, role, type: "access", iat, exp }`. **Never contains Instagram access tokens.**
   - `cm_refresh_token`: Opaque secret (`14d`, `HttpOnly=True`, `SameSite=Lax`, `Path=/api/v1/auth`). Persisted exclusively as SHA-256 hash in `user_sessions` (`token_family_id` rotation + reuse detection).
   - `cm_csrf_token`: Cryptographic token (`HttpOnly=False`, `SameSite=Lax`, `Path=/`), verified via `X-CSRF-Token` header + `Origin`/`Referer` allowlist on all cookie-authenticated mutations.
2. **OAuth Login-CSRF Cookies (`Single-Use Redis GETDEL`, `600s` TTL):**
   - `cm_google_oauth_state`: `HttpOnly`, `SameSite=Lax`, `Path=/api/v1/auth/google` (binds Google login state + PKCE `code_verifier` in Redis).
   - `cm_ig_oauth_state`: `HttpOnly`, `SameSite=Lax`, `Path=/api/v1/instagram` (binds authenticated `owner_user_id` + nonce hash in Redis).

---

## 2. Finalized Endpoints (`/api/v1/*` Convention Applied)

> **Convention Reconciliation Note:** All endpoints follow existing FastAPI prefix `/api/v1` ([`config.py`](../../backend/app/core/config.py)). Proposed `/auth/*` and `/instagram/*` routes mount under `/api/v1/auth/*` and `/api/v1/instagram/*` (updating `/api/v1/me` -> `/api/v1/auth/me` and `POST /instagram/disconnect` -> `DELETE /api/v1/instagram/disconnect` per Owner Option 1 specification).

### 2.1 CreatorMitra Platform Authentication (`/api/v1/auth/*`)

| Method | Final Path | Auth / CSRF Required | Request Contract & Security Behavior | Success Response |
| :--- | :--- | :---: | :--- | :--- |
| `POST` | `/api/v1/auth/signup` | Public *(Rate Limited)* | `{ email, password, display_name? }` (`extra="forbid"`, **no role field accepted — `SEC-01`**). Validates password policy (`10`–`128` chars), hashes with **Argon2id**, calls `register_email_user()` hardcoding `'creator'`. Staging/production always require email verification; development defaults to auto-verification without sending email only when using a local database, and can explicitly re-enable verification. | `201 { user_id, email_verification_required: boolean }` *(or anti-enum safe message)* |
| `POST` | `/api/v1/auth/login` | Public *(Rate Limited)* | `{ email, password }`. Calls `get_platform_user_for_login(email)`; **always verifies `Argon2id` (or dummy hash if missing/Google-only) FIRST (`SEC-05`)**, returning generic `401 Invalid email or password.` on failure. Only after password succeeds checks `is_active` and `is_email_verified == True` (`403 EMAIL_NOT_VERIFIED`), creates `UserSession` (`SessionService`), mints JWT + cookies. | `200 { user: { id, email, role, display_name, is_email_verified } }` |
| `POST` | `/api/v1/auth/logout` | Auth Cookie + `X-CSRF-Token` | Revokes active `user_sessions` row (`revoked_reason='logout'`) and clears `cm_access_token`, `cm_refresh_token`, `cm_csrf_token`. **Leaves `oauth_tokens` intact.** | `204 No Content` |
| `POST` | `/api/v1/auth/logout-all` | Auth Cookie + `X-CSRF-Token` | Revokes all active sessions for `principal.user_id` (`logout_all`) and clears cookies. **Leaves `oauth_tokens` intact.** | `204 No Content` |
| `POST` | `/api/v1/auth/refresh` | Refresh Cookie + `X-CSRF-Token` | Calls `SessionService.rotate_session_preauth()`; rotates token within `token_family_id`, revokes entire family on reuse (`401 SESSION_REUSE_DETECTED`), re-issues cookies. | `200 { refreshed: true }` |
| `GET` | `/api/v1/auth/google` | Public *(Rate Limited)* | Validates safe relative `next` path; stores SHA-256 `state`, `nonce_hash`, `mode="login"`, and PKCE `code_verifier` in Redis (`600s` TTL); sets `cm_google_oauth_state`; redirects `302` to Google OIDC. | `302 Redirect` |
| `GET` | `/api/v1/auth/google/callback` | Public *(or Authenticated when `mode="link"`)* + `cm_google_oauth_state` | Clears `cm_google_oauth_state`; pops Redis state via `GETDEL`; exchanges `code` + PKCE `code_verifier`; validates Google ID token (`iss`, `aud`, RS256 signature, `nonce`, `email_verified=true`). **Login mode (`SEC-02`):** refuses silent merge on existing verified email (`/login?error=link_required`) and fails closed on unverified email (`/login?error=email_verification_required`); creates new `users` (`'creator'`) only if neither `google_sub` nor email exists. **Link mode (`SEC-02`):** verifies authenticated session == Redis `user_id` + recent re-auth token and executes `link_google_account_to_user()`. | `302 Redirect` to `/dashboard` *(or `/login?error=...`)* |
| `POST` | `/api/v1/auth/link/google` | Authenticated + Recent Password Re-Auth + `X-CSRF-Token` | Verifies current session + recent password confirmation (`<= 5m`), binds `{ user_id: principal.user_id, mode: "link", nonce_hash, code_verifier }` in Redis (`600s` TTL) + sets `cm_google_oauth_state`, returns Google OIDC authorization URL for explicit account linking (`SEC-02`). | `200 { authorization_url }` |
| `POST` | `/api/v1/auth/verify-email` | Public *(Rate Limited)* | `{ token }`. Atomically consumes SHA-256 `email_verification` token via `consume_user_verification_token`, marks `is_email_verified=True` & `email_verified_at=NOW()`. | `200 { verified: true }` |
| `POST` | `/api/v1/auth/forgot-password` | Public *(Rate Limited)* | `{ email }`. Looks up active email/password-capable user; creates `30m` single-use SHA-256 `password_reset` token & dispatches email. Always returns identical response regardless of email existence. | `202 { message: "If an account exists for that email, reset instructions have been sent." }` |
| `POST` | `/api/v1/auth/reset-password` | Public *(Rate Limited)* | `{ token, new_password }`. Validates password policy; atomically consumes `password_reset` token; updates `password_hash` (`Argon2id`); **revokes all active `user_sessions`** (`revoked_reason='password_reset'`). | `200 { password_reset: true }` |
| `GET` | `/api/v1/auth/me` | Authenticated (`get_active_principal_and_db`) | Returns authenticated user profile (`id`, `email`, `display_name`, `auth_provider`, `is_email_verified`, `role`) + summary of connected Instagram account if linked (username, status, scopes — **zero tokens**). | `200 { user, instagram_connection }` |

---

### 2.2 Post-Login Instagram OAuth Connection (`/api/v1/instagram/*`)

| Method | Final Path | Auth / CSRF Required | Request Contract & Security Behavior | Success Response |
| :--- | :--- | :---: | :--- | :--- |
| `POST` | `/api/v1/instagram/connect` | Authenticated + Verified Email + `X-CSRF-Token` | Binds `{ user_id: principal.user_id, nonce_hash, next_path }` to SHA-256 `state` in Redis (`600s` TTL), sets `cm_ig_oauth_state` (`HttpOnly`, `Path=/api/v1/instagram`), builds Meta authorization URL (`MetaOAuthProvider`). | `200 { authorization_url }` |
| `GET` | `/api/v1/instagram/callback` | Authenticated Session + `cm_ig_oauth_state` | Clears `cm_ig_oauth_state`; validates active CreatorMitra session (`principal.user_id`); atomically pops Redis state (`GETDEL`) and **enforces `state.user_id == principal.user_id`**; exchanges code for long-lived token; verifies Professional account (`Creator`/`Business`); encrypts via `TokenVaultService` (`MultiFernet`); upserts `social_accounts` + `oauth_tokens` for `principal.user_id` (`409` -> `/instagram-connect?error=instagram_already_linked` if owned by another user). **Never modifies `user_sessions`.** | `302 Redirect` to `/dashboard` or `/instagram-connect?connected=true` |
| `GET` | `/api/v1/instagram/status` | Authenticated | Returns connected Instagram metadata (`ig_user_id`, `username`, `account_type`, `connection_status`, `granted_scopes`, `expires_at`, `last_synced_at`) or `{ connected: false }`. | `200` |
| `DELETE` | `/api/v1/instagram/disconnect` | Authenticated + `X-CSRF-Token` | Marks `social_accounts.connection_status='disconnected'`, revokes/clears `oauth_tokens`, halts Phase 7 `meta_sync` jobs. **Platform `user_sessions` remain active.** | `200 { connection_status: "disconnected" }` |
| `POST` | `/api/v1/instagram/deauthorize` | Meta `signed_request` HMAC-SHA256 | Verifies `signed_request`; executes `handle_meta_deauthorize(ig_user_id)` revoking `social_accounts` & `oauth_tokens` only. | `200 { status: "revoked" }` |
| `POST` | `/api/v1/instagram/data-deletion` | Meta `signed_request` HMAC-SHA256 | Verifies `signed_request`; deletes Instagram connection/analytics data (`social_accounts`/`oauth_tokens`/IG media) without silently breaking non-IG data rules; returns `{ url, confirmation_code }`. | `200 { url, confirmation_code }` |
| `GET` | `/api/v1/instagram/data-deletion/{confirmation_code}` | Public | Queries `data_deletion_requests` via `SECURITY INVOKER` RLS (`app.deletion_confirmation_code`). | `200 { confirmation_code, status }` |

---

## 3. Session & Token Isolation Guarantees

1. **`user_sessions` Never Grants Meta Access:** Platform cookies authenticate CreatorMitra API routes only (`owner_user_id` scoping + `creatormitra_app` RLS).
2. **`oauth_tokens` Never Authenticates CreatorMitra Logins:** Encrypted Meta tokens live solely in PostgreSQL (`TokenVaultService` AES-128-CBC + HMAC-SHA256 via `MultiFernet`), decrypted strictly in-memory inside backend Instagram sync workers/services.
3. **Failure & Revocation Containment:** If Meta returns error code `190` or a user disconnects/deauthorizes Instagram, `social_accounts.connection_status` transitions to `expired`/`revoked`/`disconnected`, while CreatorMitra dashboard access (including uploaded `user_upload` CSV/JSON analytics) continues functioning normally under the user's active platform session.
