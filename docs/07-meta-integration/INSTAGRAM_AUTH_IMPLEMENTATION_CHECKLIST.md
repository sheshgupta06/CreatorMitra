# CreatorMitra — Instagram-Exclusive Auth Implementation Checklist

**Document ID:** `CM-META-003`  
**Phase:** Phase 3-AUTH Engineering Execution & Gate Checklist  
**Primary References:** [`INSTAGRAM_AUTH_ARCHITECTURE.md`](./INSTAGRAM_AUTH_ARCHITECTURE.md), [`AUTH_IMPLEMENTATION_PLAN.md`](../04-engineering/AUTH_IMPLEMENTATION_PLAN.md), [`API_SPEC.md`](../03-architecture/API_SPEC.md), [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md), [`SECURITY.md`](../04-engineering/SECURITY.md), [`DECISIONS.md`](../03-architecture/DECISIONS.md) (`AD-011`, `AD-012`)  
**Scope Rule:** Documentation checklist only. Do **not** check off Meta App Review or production gates without empirical verification.

---

## 1. Meta App Configuration
- [ ] Create / select the Meta Developer App configured for **Instagram API with Instagram Login** (*Instagram > API setup with Instagram login* — no Facebook Page link required).
- [ ] Keep App Mode in **Development Mode** (`Standard Access`) during Phase 3-AUTH implementation and internal testing.
- [ ] Add `Own Test Account` and developer team Instagram **Professional (`Creator` or `Business`)** accounts under *App Roles > Roles / Instagram Testers*, and verify invite acceptance inside the tester Instagram account settings.
- [ ] Populate backend config/secrets strictly via environment variables (`META_APP_ID`, `META_APP_SECRET`, `META_REDIRECT_URI`, `META_SCOPES`) — never in source code or `NEXT_PUBLIC_*` frontend variables.
- [ ] Enforce fail-closed startup validation in `backend/app/core/config.py` when `APP_ENV in {"staging", "production"}` and any `META_*` secret is missing or placeholder (`AD-010`, `AD-011`).

---

## 2. OAuth Redirect URI & Local HTTPS Strategy
- [ ] Register exact byte-for-byte callback URL (`META_REDIRECT_URI`, e.g., `https://localhost:3000/api/v1/auth/instagram/callback` or tunnel URL `https://<subdomain>.ngrok-free.app/api/v1/auth/instagram/callback`) in Meta App Dashboard *Valid OAuth Redirect URIs*.
- [ ] Add matching hostname to Meta App **App Domains** if required by dashboard validation.
- [ ] Enforce **HTTPS** for all non-unit-test OAuth callbacks (`https://` mandatory in `staging`/`production` startup checks).
- [ ] Configure chosen local HTTPS workflow (`UD-14`): local `mkcert` HTTPS proxy for interactive dev and/or `ngrok` / Cloudflare Tunnel when testing Meta-initiated webhooks (`deauthorize` / `data-deletion`).

---

## 3. Required Permissions & Eligibility
- [ ] Configure default requested OAuth scopes: `instagram_business_basic,instagram_business_manage_insights` (comma-separated per Meta Instagram Login spec).
- [ ] Enforce **Professional Account Eligibility** after `/me`: permit only `Creator` (`MEDIA_CREATOR` / `creator`) and `Business` (`BUSINESS` / `business`) accounts; reject **Personal** Instagram accounts cleanly without persisting `users` or `oauth_tokens`.
- [ ] Store exact approved scopes into `social_accounts.granted_scopes` (`JSONB`) rather than assuming all requested permissions were granted.
- [ ] Handle partial grant cleanly: if `instagram_business_basic` is granted without `instagram_business_manage_insights`, complete login (`connection_status = 'connected'`) while marking `Module 6` Audience Insights and reach/views Insights unavailable (`permission_missing`) rather than fabricating `0`s or calling blocked endpoints.
- [ ] Preserve `<100` follower rule awareness: never promise demographic or `online_followers` metrics unless both `instagram_business_manage_insights` is granted **and** account meets Meta eligibility.

---

## 4. State Validation & Login-CSRF Protection
- [ ] On `GET /api/v1/auth/instagram/start`: validate `next` query path strictly as an internal relative path (reject protocol-relative `//` or external URLs).
- [ ] Generate cryptographic `state` (`>= 32` bytes) and `state_nonce` (`>= 32` bytes).
- [ ] Store `SHA-256(state)` in Redis (`cm:oauth:state:{state_hash}` -> `{ nonce_hash, next_path }`) with **600s TTL**.
- [ ] Set `cm_oauth_state` cookie (`HttpOnly=True`, `Secure=cookie_secure`, `SameSite=Lax`, `Path=/api/v1/auth/instagram`, `Max-Age=600`).
- [ ] On `GET /api/v1/auth/instagram/callback`: atomically pop `cm:oauth:state:{SHA-256(state)}` from Redis (`GETDEL`) for strict single-use consumption, verify `cm_oauth_state` cookie nonce via `hmac.compare_digest`, and clear `cm_oauth_state` on every exit path.
- [ ] Handle user denial (`?error=access_denied`) and missing/expired/mismatched `state` cleanly with safe `/login?error=...` redirects.

---

## 5. Token Exchange (`api.instagram.com` -> `graph.instagram.com`)
- [ ] Strip trailing `#_` from authorization `code` if appended by Instagram's redirect.
- [ ] Execute server-side short-lived exchange (`POST https://api.instagram.com/oauth/access_token` form-urlencoded with `client_id`, `client_secret`, `grant_type=authorization_code`, `redirect_uri`, `code`).
- [ ] Immediately exchange short-lived token (1h TTL) for ~60-day long-lived token (`GET https://graph.instagram.com/access_token?grant_type=ig_exchange_token&client_secret=...&access_token=...`).
- [ ] Query `GET https://graph.instagram.com/me?fields=id,user_id,username,account_type&access_token=...` to confirm canonical identity, username, and Professional eligibility.
- [ ] Verify canonical `ig_user_id` alignment across `oauth/access_token`, `/me` (`id` vs `user_id`), and `signed_request` (`UD-12`).
- [ ] Implement proactive ~60-day token refresh helper (`GET https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token`) and Meta error code `190` handling transitioning `connection_status` to `'expired'`/`'revoked'`.

---

## 6. Token Encryption & Secret Hygiene
- [ ] Add `cryptography` to `backend/requirements.txt` and `OAUTH_TOKEN_ENCRYPTION_KEY` to config + startup validation.
- [ ] Implement `TokenVaultService` (`Fernet` / `MultiFernet` for key rotation readiness) encrypting access tokens prior to DB write (`oauth_tokens.encrypted_access_token`) and decrypting strictly in-memory when calling `graph.instagram.com`.
- [ ] Verify structured logging redaction (`logging.py`) scrubs `META_APP_SECRET`, `access_token`, `signed_request`, `OAUTH_TOKEN_ENCRYPTION_KEY`, `cm_access_token`, `cm_refresh_token`, and `cm_oauth_state`.
- [ ] Confirm Meta tokens and `META_APP_SECRET` never appear in API responses, cookies, JWT claims, URLs, or frontend state.

---

## 7. User Identity Mapping & Schema Migration (`0003`)
- [ ] Author and verify Alembic migration `0003_instagram_exclusive_auth`:
  - Alter `users`: make `email` nullable, constrain `auth_provider = 'instagram'`, deprecate/remove reliance on `password_hash`, `google_sub`, and `is_email_verified`.
  - Create `social_accounts` with **`UNIQUE(platform, ig_user_id)`** (1:1 identity anchor) and `oauth_tokens` (`UNIQUE(social_account_id)`).
- [ ] **First-Time Login Transaction:** Atomically insert `users`, `user_roles(role='creator')`, `social_accounts`, and encrypted `oauth_tokens`.
- [ ] **Returning Login Transaction:** Look up `(platform='instagram', ig_user_id)` -> check `user.is_active` and `deleted_at IS NULL` -> update `username`, `account_type`, `granted_scopes`, `connection_status='connected'`, and upsert `oauth_tokens` (`revoked_at = NULL`).
- [ ] Confirm concurrent/repeated callback logins never create duplicate `users` rows.

---

## 8. Application Session Creation & Isolation
- [ ] Create `UserSession` via `SessionService.create_session(user.id)` storing only `SHA-256(refresh_token)` + `token_family_id`.
- [ ] Issue 15-minute `HS256` `cm_access_token` (`HttpOnly`), 14-day `cm_refresh_token` (`HttpOnly`, `Path=/api/v1/auth`), and `cm_csrf_token` (`HttpOnly=False`, readable by frontend JS) with explicit `COOKIE_SECURE` and `COOKIE_SAMESITE` flags.
- [ ] Expose `POST /api/v1/auth/refresh` (with `verify_csrf_request`, `is_active`/`deleted_at` re-check, and entire `token_family_id` revocation on reuse detection) and `GET /api/v1/me`.
- [ ] Wire `X-CSRF-Token` injection and single-flight `401 -> /refresh` retry in [`frontend/src/lib/api-client.ts`](../../frontend/src/lib/api-client.ts).
- [ ] Render `"Continue with Instagram"` as the sole auth button on `/login` (zero email/password/Google controls; `320px`–`1920px` responsive + WCAG 2.1 AA per `DD-001`).

---

## 9. Logout & Disconnect
- [ ] `POST /api/v1/auth/logout`: Requires authenticated session + `verify_csrf_request`; revokes current `user_sessions` row (`revoked_reason = 'logout'`) and expires auth cookies (`204`); leaves `oauth_tokens` intact only until explicit disconnect.
- [ ] `POST /api/v1/auth/logout-all`: Requires authenticated session + `verify_csrf_request`; revokes all active `user_sessions` for user (`revoked_reason = 'logout_all'`).
- [ ] `POST /api/v1/instagram/disconnect`: Requires authenticated session + `verify_csrf_request`; halts pending `meta_sync` jobs, revokes/clears `oauth_tokens`, marks `social_accounts.connection_status = 'disconnected'`, **revokes all active `user_sessions` (`revoked_reason = 'instagram_disconnected'`)**, and clears app cookies (`200`).
- [ ] Verify returning later via `"Continue with Instagram"` logs back into the same `users` account and restores `connection_status = 'connected'`.

---

## 10. Deauthorization Callback (`POST /api/v1/instagram/deauthorize`)
- [ ] Parse `signed_request` (`encoded_sig.payload`) from Meta form/JSON POST.
- [ ] Verify `HMAC-SHA256(payload, META_APP_SECRET)` using constant-time comparison (`hmac.compare_digest`); return `400`/`403` on missing or invalid signatures.
- [ ] Extract `user_id`, match `social_accounts` (`platform='instagram', ig_user_id=str(user_id)`), mark `connection_status = 'revoked'`, purge/revoke `oauth_tokens`, and revoke all active `user_sessions` (`revoked_reason = 'meta_deauthorize'`).
- [ ] Return `200 OK` idempotently even if user was already revoked/absent.

---

## 11. Data Deletion Callback (`POST /api/v1/instagram/data-deletion` & `DELETE /api/v1/me`)
- [ ] Verify Meta `signed_request` HMAC-SHA256 signature on `POST /api/v1/instagram/data-deletion`.
- [ ] Generate unique `confirmation_code`, persist deletion status tracker, execute/enqueue full cascade purge (`oauth_tokens`, `social_accounts`, `creator_profiles`, `media`, `media_insights`, `media_performance_history`, `audience_insights`, `analysis_reports`, `ai_recommendations`, `content_ideas`, queued S3 objects, `user_sessions`, `users`).
- [ ] Return exact Meta-compliant JSON: `{ "url": "https://<app-domain>/data-deletion?code=<confirmation_code>", "confirmation_code": "<confirmation_code>" }`.
- [ ] Expose `GET /api/v1/instagram/data-deletion/{confirmation_code}` + public `/data-deletion` frontend status page showing sanitized deletion status (`pending` / `completed`) without PII.
- [ ] Support in-app `DELETE /api/v1/me` (authenticated + `X-CSRF-Token`) executing the same cascade purge and clearing cookies (`202`/`204`).

---

## 12. Automated Tests (CI / Local `creatormitra_test` + Mocked Meta Transport)
- [ ] **Schema & Migration Tests:** Verify `alembic upgrade head` -> `downgrade` -> `upgrade` (`0001` -> `0002` -> `0003`) on `creatormitra_test` and enforce `UNIQUE(platform, ig_user_id)` constraint.
- [ ] **OAuth Flow Integration Tests (`httpx.MockTransport` + real Redis + PostgreSQL):**
  - `/start` sets `cm_oauth_state` cookie + Redis `state` TTL and redirects to `www.instagram.com/oauth/authorize`.
  - `/callback` rejects missing/expired/replayed `state`, missing `cm_oauth_state` cookie, and `?error=access_denied`.
  - `/callback` rejects **Personal** IG account without creating DB rows.
  - First-time login creates `users`, `user_roles('creator')`, `social_accounts`, encrypted `oauth_tokens` (`ciphertext != plaintext`), and `user_sessions`.
  - Returning login resolves the exact same `users.id` (zero duplicate rows) and updates `oauth_tokens`.
- [ ] **Session, Security & Webhook Tests:**
  - Refresh rotation + reuse detection revoking full `token_family_id`.
  - `/logout`, `/logout-all`, `/instagram/disconnect`, and `DELETE /me` invalidate prior sessions (`401` on subsequent API call).
  - Valid & tampered HMAC `signed_request` tests for `/deauthorize` and `/data-deletion` + status lookup.
  - `403` on missing/mismatched `X-CSRF-Token` or disallowed `Origin`, `429` on Redis rate-limit breach, `403` for `creator` accessing `admin` route, and cross-user `owner_user_id` isolation.
- [ ] **Frontend Tests:** Vitest (`api-client.ts` `X-CSRF-Token` & `401 -> /refresh` retry) + Playwright (`/login` shows only "Continue with Instagram", error banners, keyboard nav, `320px`–`1920px` overflow check).

---

## 13. Development Mode Manual Tests (Real Meta App + Tester Account)
- [ ] Add `Own Test Account` (Professional `Creator`/`Business`) as an Instagram Tester in Meta App Dashboard and accept the Tester invitation inside Instagram Settings.
- [ ] Complete live `"Continue with Instagram"` flow over HTTPS (`mkcert` or `ngrok`) and confirm DB records (`users`, `social_accounts`, encrypted `oauth_tokens`, `user_sessions`) without plaintext tokens in logs.
- [ ] Verify returning login signs into the exact same `users.id`.
- [ ] Test declining `instagram_business_manage_insights` (or toggling in Instagram dialog) -> confirm login succeeds and Insights screens show `permission_missing` cleanly without crashing.
- [ ] Test Personal Instagram account rejection UX cleanly.
- [ ] Trigger real **Deauthorize** / **Data Deletion** webhook test via Meta App Dashboard against `ngrok`/staging HTTPS URL and verify signature validation, session revocation, and `{ url, confirmation_code }` response.
- [ ] Confirm non-tester external account is blocked by Meta Development Mode as expected before App Review.

---

## 14. Production Approval Gates (Public Launch Blockers)
- [ ] **Meta App Review (`Advanced Access`):** Submit and obtain approval for `instagram_business_basic` (and `instagram_business_manage_insights` for Insights/Phase 7) with screencasts, reviewer test credentials, and written instructions.
- [ ] **Business Verification:** Complete Meta Business Suite verification if required by Meta App Review.
- [ ] **Public Legal & Compliance URLs (`RSK-10`):** Publish HTTPS **Privacy Policy**, **Terms of Service**, **Deauthorize Callback URL**, and **Data Deletion Callback URL** + live `/data-deletion` status page.
- [ ] **Cookie & Domain Topology Locked (`UD-13`):** Verify cross-origin cookie behavior (`SameSite=Lax` shared parent domain vs `SameSite=None; Secure`) across deployed Vercel frontend and FastAPI API over HTTPS.
- [ ] **Supabase Production Hardening (`AD-012`):** Enable Supabase automated backups / PITR, set `DATABASE_SSL_MODE=require`, separate `DIRECT_DATABASE_URL` for Alembic, and pass fail-closed startup secret checks.
- [ ] Switch Meta App from **Development Mode** -> **Live Mode** only after all checklist gates above pass.
