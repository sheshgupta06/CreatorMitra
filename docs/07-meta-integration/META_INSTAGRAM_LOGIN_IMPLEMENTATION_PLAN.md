# CreatorMitra — Instagram Login (Primary) Implementation Plan

**Document ID:** `CM-META-011`  
**Date:** `2026-12-13`  
**Stage:** Phase 4.3 Stage 1 — Architecture Preparation Only *(No source code, `.env`, migrations, or Meta Dashboard changes)*  
**Primary Authority:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf), [`META_AUTHENTICATION_STRATEGY_DECISION.md`](./META_AUTHENTICATION_STRATEGY_DECISION.md), [`DECISIONS.md`](../03-architecture/DECISIONS.md) (`AD-011`–`AD-016`), [`API_SPEC.md`](../03-architecture/API_SPEC.md), [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md), [`SECURITY.md`](../04-engineering/SECURITY.md), [`PHASE_4_3_0_OAUTH_READINESS_AUDIT.md`](../04-engineering/PHASE_4_3_0_OAUTH_READINESS_AUDIT.md)  
**Product Scope Preservation:** Preserves all **12 original CreatorMitra modules** (`AI-Powered Creator Intelligence & Growth Platform`) and **12 development phases**. **Comment-to-DM Automation** remains strictly **Proposed Module 13**.

---

## 1. Selected Product Path & Official Meta Verification

- **Official Meta Product:** **Instagram API with Instagram Login (*Business Login for Instagram*)** (`developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login`).
- **Why Primary (`AD-016`):** Supports independent **Instagram Professional (`Creator` and `Business`)** accounts directly via Instagram credentials with **no Facebook Page required** and **no Meta Business Portfolio required**, resolving the Business Portfolio and `business_management` discovery blockers identified in [`META_SUAT_FINAL_COMPATIBILITY_AUDIT.md`](./META_SUAT_FINAL_COMPATIBILITY_AUDIT.md).
- **Dashboard Credential Distinction (`Verified`):** Meta App Dashboard issues a dedicated **`Instagram App ID` and `Instagram App Secret`** under *Instagram > API setup with Instagram login*, distinct from the parent Facebook Meta App ID/Secret (`META_APP_ID`/`META_APP_SECRET`) used by the optional secondary Unified Login path.
- **API Version & Base Hosts:** Authorization via `https://www.instagram.com`, short-lived exchange via `https://api.instagram.com`, long-lived exchange, refresh, `/me`, and Insights via `https://graph.instagram.com` (`v27.0` verified current as of Nov 4, 2026; configurable via `INSTAGRAM_API_VERSION`).

---

## 2. Exact OAuth Flow & Endpoints

### 2.1 CreatorMitra HTTP Endpoints ([`API_SPEC.md`](../03-architecture/API_SPEC.md), [`AD-014`](../03-architecture/DECISIONS.md))

| Purpose | Method & Path | Redirect / Output Behavior |
| :--- | :--- | :--- |
| **Initiate Auth** | `GET /api/v1/auth/instagram/start` | Validates relative `next`, creates Redis state (`600s`) + `HttpOnly` `cm_oauth_state` cookie, returns `302` to `https://www.instagram.com/oauth/authorize`. |
| **OAuth Callback** | `GET /api/v1/auth/instagram/callback` | Validates single-use Redis state (`GETDEL`) + `cm_oauth_state` cookie, executes token exchanges + `/me` eligibility check, provisions/resolves user via `creatormitra_app`, issues app cookies, returns `302` to validated `next_path` or `/login?error=...`. |
| **Exact `INSTAGRAM_REDIRECT_URI`** | Prod: `https://app.creatormitra.com/api/v1/auth/instagram/callback`<br>Local (`mkcert` proxy): `https://localhost:3000/api/v1/auth/instagram/callback`<br>Tunnel (webhooks): `https://<tunnel-host>/api/v1/auth/instagram/callback` | Must match Meta App Dashboard *Valid OAuth Redirect URIs* byte-for-byte over HTTPS. |

### 2.2 Server-to-Server Meta Protocol Sequence

1. **Authorization Redirect (`GET https://www.instagram.com/oauth/authorize`):**
   Query parameters: `client_id={INSTAGRAM_APP_ID}`, `redirect_uri={INSTAGRAM_REDIRECT_URI}`, `response_type=code`, `scope={INSTAGRAM_SCOPES}` (comma-separated: `instagram_business_basic,instagram_business_manage_insights`), `state={opaque_state}`.
2. **Short-Lived Token Exchange (`POST https://api.instagram.com/oauth/access_token`):**
   `application/x-www-form-urlencoded`: `client_id`, `client_secret={INSTAGRAM_APP_SECRET}`, `grant_type=authorization_code`, `redirect_uri`, `code` *(strip any trailing `#_` appended by Meta)*. Returns `{ access_token (~1h), user_id, permissions }`.
3. **Long-Lived Token Exchange (`GET https://graph.instagram.com/access_token`):**
   Query parameters: `grant_type=ig_exchange_token`, `client_secret={INSTAGRAM_APP_SECRET}`, `access_token={short_lived_token}`. Returns `{ access_token (~60d), token_type: "bearer", expires_in }`.
4. **Account Discovery & Eligibility Check (`GET https://graph.instagram.com/{INSTAGRAM_API_VERSION}/me`):**
   Query parameters: `fields=id,user_id,username,account_type`, `access_token={long_lived_token}`.
   - **Parser Rule:** Support both direct JSON object (`{ id, user_id, username, account_type }`) and `{"data": [{ ... }]}` response envelopes; normalize canonical `ig_user_id` per `UD-12` parity check.
   - **Eligibility Enforcement:** Require `account_type IN {"MEDIA_CREATOR", "BUSINESS", "creator", "business"}`. Personal accounts are rejected cleanly (`/login?error=professional_account_required`) with zero DB writes.

---

## 3. Common Meta Provider Abstraction (`Stage 4.3.4` Refactor)

To avoid locking OAuth/Sync services to one Meta flow while keeping Business Login for Instagram (Primary) and Unified Login SUAT (Optional Secondary) strictly non-interchangeable internally:

- Define a provider contract in `backend/app/modules/meta/provider.py` (protocol `MetaOAuthProvider`):
  - `build_authorization_url(state: str, redirect_uri: str) -> str`
  - `exchange_code_for_profile(code: str, redirect_uri: str) -> MetaAuthenticatedAccount` *(returns normalized `provider_key` [`'instagram_login'` | `'unified_login'`], `ig_user_id`, `username`, `account_type`, `granted_scopes`, `access_token`, `expires_in`, and optional `client_business_id` / `app_scoped_user_id`)*
  - `refresh_long_lived_token(access_token: str) -> MetaRefreshedToken | None` *(supported on `InstagramLoginProvider`; no-op / status check on non-expiring Unified Login `BISU`)*
  - `verify_signed_request(signed_request: str) -> MetaSignedRequestPayload` *(uses provider-appropriate secret)*
- Concrete Implementations:
  - **`InstagramLoginProvider` (PRIMARY — Implemented in Phase `4.3.4`–`4.3.5`)**: Uses `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET`, `api.instagram.com`, and `graph.instagram.com`.
  - **`UnifiedLoginProvider` (OPTIONAL SECONDARY — Deferred behind explicit feature flag / Phase 7+ or Agency track)**: Uses `META_APP_ID`, `META_APP_SECRET`, `META_LOGIN_CONFIG_ID`, `graph.facebook.com`, and `client_business_id`.

---

## 4. Required Environment Variables (`No Secrets Committed`)

| Variable | Target Provider | Validation Rules (`Settings` in `config.py`) |
| :--- | :---: | :--- |
| `INSTAGRAM_APP_ID` | **Primary** | Required non-empty in `staging`/`production` and on Instagram Login `/start`/`/callback`. |
| `INSTAGRAM_APP_SECRET` | **Primary** | Required non-empty/non-placeholder in `staging`/`production`; scrubbed in logs (`"secret"` rule). |
| `INSTAGRAM_REDIRECT_URI` | **Primary** | Exact HTTPS URI required in `staging`/`production`. |
| `INSTAGRAM_API_VERSION` | **Primary** | Default `"v27.0"`, regex `^v\d+\.\d+$`. |
| `INSTAGRAM_SCOPES` | **Primary** | Default `"instagram_business_basic,instagram_business_manage_insights"`. |
| `ADMIN_IG_USER_IDS` | Platform (`AD-015`) | Single owner `ig_user_id` max (`<= 1` ID validated; fail-closed empty). |
| `REDIS_URL` | Platform | Existing setting; localhost prohibited in `staging`/`production`. |
| `TOKEN_ENCRYPTION_KEYS` | Vault (`MultiFernet`) | Comma-separated `version:fernet_key` ring (`>= 1` valid Fernet key); required in `staging`/`production`. |
| `TOKEN_ENCRYPTION_ACTIVE_KEY_VERSION` | Vault | Default `"v1"`; must match a key present in `TOKEN_ENCRYPTION_KEYS`. |
| `DATA_DELETION_HASH_PEPPER` | Compliance | `>= 32` chars in `staging`/`production` for HMAC-SHA256 `ig_user_id_hash`. |
| `ACCESS_COOKIE_NAME`, `REFRESH_COOKIE_NAME`, `COOKIE_SECURE`, `COOKIE_SAMESITE` | App Session | Already implemented in `config.py` (`COOKIE_SECURE=True` enforced in `staging`/`prod`). |
| `META_APP_ID`, `META_APP_SECRET`, `META_LOGIN_CONFIG_ID` | *Optional Secondary* | Optional unless secondary Unified Login adapter is enabled. |

---

## 5. Permission Matrix (`Instagram Login`)

| Scope Name (`Instagram Login`) | Original Modules Covered | Grant Handling | App Review Tier |
| :--- | :--- | :--- | :--- |
| **`instagram_business_basic`** | Auth login (`Module 2`), `Module 3` Profile Intelligence, `Module 4` Content Analyzer, `Module 5` Basic Likes/Comments | **Mandatory for login** (verified from `/oauth/access_token` `permissions` response). | Standard (Testers) / **Advanced Access** (Public) |
| **`instagram_business_manage_insights`** | `Module 2` Insights Sync, `Module 5` Reach/Views/Saves/Shares, **`Module 6` Audience Insights** (`>= 100` followers) | **Optional graceful degrade:** If user unchecks it, login succeeds (`connection_status='connected'`); Insights endpoints return `null` + `availability_status='permission_missing'`. | Standard (Testers) / **Advanced Access** (Public) + Business Verification |
| *(`instagram_business_manage_comments`, `instagram_business_manage_messages`)* | *Not requested for Core Modules `1–12` MVP* | Reserved strictly for **Proposed `Module 13` (Comment-to-DM Automation)** if separately authorized later. | Separate Future App Review |

---

## 6. Token Lifecycle, Storage, Refresh & Revocation

1. **Storage (`oauth_tokens`):** Encrypt ~60-day long-lived token via `TokenVaultService` (`MultiFernet`) before persistence; store ciphertext, `encryption_key_version`, `token_type='bearer'`, exact UTC `expires_at = NOW() + expires_in`, and `revoked_at = NULL`.
2. **Proactive Refresh (`>= 24h` Age & `< 14d` Remaining):** Call `GET https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token&access_token={decrypted_token}`, re-encrypt new token with active key version, and update `expires_at`.
3. **Upstream Expiry / Revocation (`Error Code 190` / `InvalidToken`):** Set `social_accounts.connection_status` to `'expired'` or `'revoked'`, set `oauth_tokens.revoked_at = NOW()`, stop retry loops, keep CreatorMitra `user_sessions` functional for uploaded/historical analytics, and show `"Reconnect Instagram"` prompt.
4. **Disconnect & Meta Webhooks:**
   - `POST /api/v1/instagram/disconnect` (auth + `verify_csrf_request`): revokes `oauth_tokens`, marks `social_accounts.connection_status='disconnected'`, **revokes all `user_sessions`** (`revoked_reason='instagram_disconnected'`), clears cookies (`200`).
   - `POST /api/v1/instagram/deauthorize` (`signed_request` HMAC-SHA256 verified against `INSTAGRAM_APP_SECRET`): executes `public.handle_meta_deauthorize(p_ig_user_id)` returning `200` idempotently.
   - `POST /api/v1/instagram/data-deletion` (`signed_request` HMAC-SHA256 verified): invokes narrow `0004` `SECURITY DEFINER` `public.handle_meta_data_deletion(...)`, deletes user PII (`CASCADE`), records non-PII `data_deletion_requests` row, and returns `{ "url": "https://<domain>/data-deletion?code=...", "confirmation_code": "..." }`.

---

## 7. Database Readiness & Minimal Changes Needed

- **Existing [`0003_instagram_auth_foundation.py`](../../backend/migrations/versions/0003_instagram_auth_foundation.py) (`users`, `user_roles`, `user_sessions`, `social_accounts`, `oauth_tokens`, `data_deletion_requests`, and `3` `SECURITY DEFINER` helpers):**
  - **100% READY without modifications for Stages `4.3.1`–`4.3.7`!**
  - Specifically, `social_accounts` already matches `(platform='instagram', ig_user_id)` `UNIQUE`, `account_type` already allows `'creator'`, `'business'`, `'MEDIA_CREATOR'`, `'BUSINESS'`, `granted_scopes` stores `JSONB`, `oauth_tokens.expires_at` stores 60-day expiry timestamps, and `resolve_or_provision_instagram_user(...)` handles both first-time provisioning (`p_assign_admin_on_create`) and returning login safely under `creatormitra_app` (`NOBYPASSRLS`).
- **Minimum Required Schema Addition (Only `Migration 0004` Before `Stage 4.3.8`):**
  1. Add `public.handle_meta_data_deletion(p_ig_user_id TEXT, p_ig_user_id_hash TEXT, p_confirmation_code TEXT)` (`SECURITY DEFINER`, `SET search_path = pg_catalog, public`, `EXECUTE` strictly `TO creatormitra_app`) so Meta's unauthenticated data-deletion webhook can cascade-purge under `creatormitra_app` `NOBYPASSRLS` and persist the `data_deletion_requests` receipt.
  2. *(Deferred Optional Additive Fields for Future Secondary Unified Login Track):* Only if/when `UnifiedLoginProvider` is later implemented, add nullable indexed `client_business_id`, `meta_app_scoped_user_id`, and `auth_flow_type` on `social_accounts` + `handle_business_integration_uninstall`.

---

## 8. Error Handling & Security Requirements

- **OAuth Error Mapping:** `?error=access_denied` -> `/login?error=instagram_cancelled`; missing/replayed Redis state or nonce mismatch -> `/login?error=oauth_state_invalid`; Personal account -> `/login?error=professional_account_required`; missing `instagram_business_basic` or upstream `5xx` -> `/login?error=instagram_auth_failed`; inactive/deleted returning user -> `/login?error=account_unavailable`; always clear `cm_oauth_state` cookie on every callback branch.
- **Security Enforcement (`AD-010`–`AD-015`):**
  - Redis fail-closed `503` if unavailable during `/start` or `/callback`.
  - Strict relative `next_path` sanitization (reject `//`, schemes, backslashes, encoded bypasses).
  - Redis sliding/fixed-window rate limits (`20/5m` IP on `/start` & `/callback`, `30/5m` IP on `/refresh`, strict IP limit on webhooks).
  - Secret scrubbing in `logging.py` (`code`, `signed_request`, `access_token`, `instagram_app_secret`, `token_encryption_keys`, `data_deletion_hash_pepper`).
  - Zero cross-tenant access (`creatormitra_app` `NOBYPASSRLS`, transaction-local `app.current_user_id`).

---

## 9. Impact on Existing Stage `4.3.1`–`4.3.10` Plan (`PHASE_4_3_0_OAUTH_READINESS_AUDIT.md`)

- **Unchanged Stages:** `4.3.3` (Redis OAuth state store & rate limiter), `4.3.6` (`/refresh`, `/logout`, `/logout-all`, `/me`), `4.3.7` (`/instagram/status`, `/disconnect`, proactive `refresh_access_token`), `4.3.9` (Frontend Next.js edge proxy + `"Continue with Instagram"` UI).
- **Revised Stages:**
  - **`Stage 4.3.1`:** Use `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET`, `INSTAGRAM_REDIRECT_URI`, `INSTAGRAM_API_VERSION`, `INSTAGRAM_SCOPES` (Primary) alongside `TOKEN_ENCRYPTION_KEY`, `TOKEN_ENCRYPTION_PREVIOUS_KEYS`, `TOKEN_ENCRYPTION_KEY_VERSION` (`TOKEN_ENCRYPTION_KEY*` ring) and `DATA_DELETION_HASH_PEPPER`, plus optional placeholder support for secondary Unified Login (`META_LOGIN_CONFIG_ID`).
  - **`Stage 4.3.2`:** Implement **`TokenVaultService` (`MultiFernet`) ONLY**. `signed_request` HMAC-SHA256 verification and deletion identity hashing are intentionally decoupled from symmetric token encryption and moved to **`Stage 4.3.8`** (Meta Compliance Webhooks).
  - **`Stage 4.3.4`:** Introduce `MetaOAuthProvider` abstraction + implement `InstagramLoginProvider` (`api.instagram.com` + `graph.instagram.com`) cleanly instead of un-abstracted concrete calls.
  - **`Stage 4.3.5`:** Wire `/auth/instagram/start|callback` against `MetaOAuthProvider` (default `InstagramLoginProvider`), returning clean error states and setting `cm_access_token`/`cm_refresh_token`/`cm_csrf_token`.
  - **`Stage 4.3.8`:** Implement `signed_request` HMAC-SHA256 verification (`INSTAGRAM_APP_SECRET`) and salted deletion identifier hashing (`DATA_DELETION_HASH_PEPPER`) in a dedicated webhook security module (strictly decoupled from `TokenVaultService` / `MultiFernet`), alongside `/deauthorize`, `/data-deletion`, and narrowed migration `0004` (`handle_meta_data_deletion`; no `client_business_id` / `business_integration_uninstall` needed until Secondary Unified Login is enabled).

---

## 10. Test, Development Mode & App Review Plan

1. **Automated Unit & Integration Suite (`httpx.MockTransport` + `creatormitra-redis` + `creatormitra_test` under `creatormitra_app`):**
   - `TokenVaultService` `MultiFernet` encrypt/decrypt/rotate/`InvalidToken`; `signed_request` valid/tampered/wrong-algo.
   - Redis `GETDEL` single-use state + replay block + `next_path` open-redirect vector rejection + `429` rate limit.
   - `InstagramLoginProvider` `MockTransport`: `#_` stripping, short->long exchange, `/me` object & `data[]` parsing, Personal rejection, error `190`, `refresh_access_token`.
   - End-to-end `/start -> /callback`: first-time Creator (`user` vs owner `admin`), returning login idempotency, partial `manage_insights` decline, `/refresh` reuse detection, `/logout`, `/disconnect`, signed `/deauthorize`, signed `/data-deletion` + status check.
2. **Development Mode Manual Plan:**
   - Enable *Instagram > API setup with Instagram login* in Meta App Dashboard, add Creator + Business Tester accounts (`Own Test Account`), register HTTPS `https://localhost:3000/api/v1/auth/instagram/callback` (or `ngrok`), execute real login, verify `UD-12` ID parity across `/oauth/access_token.user_id`, `/me.id` vs `/me.user_id`, and `signed_request.user_id`, test Personal IG rejection & partial scope decline, and test Deauthorize/Data Deletion webhook delivery via tunnel.
3. **App Review Dependencies (Public Launch Gate):**
   - Advanced Access approval for `instagram_business_basic` and `instagram_business_manage_insights`, Business Verification (if requested by Meta), reviewer screencasts & test account instructions, and live HTTPS Privacy Policy, Terms of Service, Deauthorize Callback, and Data Deletion Status URL.
