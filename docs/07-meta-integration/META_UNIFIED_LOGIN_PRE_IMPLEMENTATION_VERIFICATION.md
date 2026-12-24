# CreatorMitra — Meta Unified Login (`config_id` + Non-Expiring `SUAT`) Pre-Implementation Verification Report

**Document ID:** `CM-META-009`  
**Audit Date:** `2026-12-13`  
**Audit Type:** Strictly Read-Only Pre-Implementation Verification *(Zero code, `.env`, migration, or Meta Dashboard changes)*  
**Recorded Meta Dashboard Configuration:**
- **Product:** Meta Instagram API (`API setup with Unified login` / Facebook Login for Business)
- **Login Variation:** `General`
- **Access Token:** `System-user access token (SUAT)` (*Business Integration System User Access Token*)
- **Expiration:** `Never`
- **Configuration ID (`config_id`):** Generated in Meta Dashboard
- **Configured Permissions (`4`):** `instagram_basic`, `instagram_manage_messages`, `instagram_manage_comments`, `instagram_manage_insights` *(configured; not yet App Review approved or verified via actual API request)*

**Primary References:** [`API_SPEC.md`](../03-architecture/API_SPEC.md), [`DECISIONS.md`](../03-architecture/DECISIONS.md) (`AD-011`–`AD-015`), [`main.py`](../../backend/app/main.py), [`config.py`](../../backend/app/core/config.py), [`UNIFIED_LOGIN_ARCHITECTURE.md`](./UNIFIED_LOGIN_ARCHITECTURE.md), [`META_UNIFIED_LOGIN_COMPATIBILITY_REPORT.md`](./META_UNIFIED_LOGIN_COMPATIBILITY_REPORT.md), [`PHASE_4_3_0_OAUTH_READINESS_AUDIT.md`](../04-engineering/PHASE_4_3_0_OAUTH_READINESS_AUDIT.md)  
**Scope Guardrail:** Preserves all **12 original CreatorMitra modules** (`AI-Powered Creator Intelligence & Growth Platform`) and **12 development phases** (`Comment-to-DM Automation` remains **Proposed Module 13**).

---

## 1. Endpoints & Exact Redirect URI Verification

### 1.1 Planned CreatorMitra Backend Endpoints ([`API_SPEC.md`](../03-architecture/API_SPEC.md), [`main.py`](../../backend/app/main.py), [`config.py`](../../backend/app/core/config.py))
- **`api_v1_prefix` (`config.py:104`):** `/api/v1` (mounted on FastAPI app in `main.py:80`).
- **OAuth Start Endpoint:** `GET /api/v1/auth/instagram/start` *(not yet implemented in `api/v1/router.py`)*
- **OAuth Callback Endpoint:** `GET /api/v1/auth/instagram/callback` *(not yet implemented in `api/v1/router.py`)*

### 1.2 Exact Redirect URIs to Register in Meta Dashboard (`META_REDIRECT_URI`)
Matches `api_v1_prefix` (`/api/v1`), the callback route (`/auth/instagram/callback`), `cm_oauth_state` cookie path (`Path=/api/v1/auth/instagram`), and **`AD-014` Single-Origin Edge Proxy** cookie rules:

| Environment | Exact Redirect URI to Register Byte-for-Byte | Prerequisite Status |
| :--- | :--- | :--- |
| **Production (`AD-014`)** | `https://app.creatormitra.com/api/v1/auth/instagram/callback` | Edge proxy & DNS deployment (`Phase 12` / Prod). |
| **Local Development (`mkcert` HTTPS Same-Origin Proxy)** | `https://localhost:3000/api/v1/auth/instagram/callback` | Requires adding `/api/v1/:path*` rewrite in [`next.config.ts`](../../frontend/next.config.ts) (`Stage 4.3.9`) + local `mkcert` HTTPS proxy + Stage `4.3.5` backend route. |
| **Webhook / Dev Tunnel Testing** | `https://<your-tunnel-domain>/api/v1/auth/instagram/callback` | Required only when testing via public HTTPS tunnel (`ngrok` / Cloudflare Tunnel). |

> **Architecture Match Warnings:**
> - Plain `http://` callback URLs are rejected by Meta HTTPS rules (for non-localhost / Unified Login) and `AD-010` staging/production startup guards.
> - Registering `https://localhost:8000/api/v1/auth/instagram/callback` directly bypasses `frontend` `:3000` same-origin proxying (`AD-014`), breaking `SameSite=Lax` single-origin parity with `cm_csrf_token` and `cm_oauth_state`.
> - **Code gap today:** [`api/v1/router.py`](../../backend/app/api/v1/router.py) currently mounts only `health.router`, and [`next.config.ts`](../../frontend/next.config.ts) does not yet rewrite `/api/v1/:path*`.

---

## 2. Official Meta Unified Login Endpoints & Architecture Support

### 2.1 Verified Meta Authorization & Token Exchange Endpoints (`developers.facebook.com`, `v27.0`)
Verified against official Meta **Facebook Login for Business (`Login variation: General`, `config_id`, `SUAT`)** documentation:

| Flow Step | Verified Endpoint & Exact Parameters |
| :--- | :--- |
| **Meta OAuth Authorize URL** *(Backend `/start` `302` target)* | `GET https://www.facebook.com/dialog/oauth`<br>`?client_id={META_APP_ID}`<br>`&config_id={META_LOGIN_CONFIG_ID}`<br>`&redirect_uri={url_encoded(META_REDIRECT_URI)}`<br>`&response_type=code`<br>`&state={opaque_csrf_state}` |
| **Meta Token Exchange Endpoint** *(Backend `/callback` server-to-server call)* | `GET https://graph.facebook.com/v27.0/oauth/access_token`<br>`?client_id={META_APP_ID}`<br>`&client_secret={META_APP_SECRET}`<br>`&redirect_uri={url_encoded(META_REDIRECT_URI)}`<br>`&code={code}` |
| **Token Inspection & Asset Discovery** *(Server-side calls after exchange)* | 1. `GET https://graph.facebook.com/v27.0/debug_token?input_token={token}&access_token={META_APP_ID}\|{META_APP_SECRET}`<br>2. `GET https://graph.facebook.com/v27.0/me?fields=client_business_id&access_token={token}`<br>3. `GET https://graph.facebook.com/v27.0/{client_business_id}/owned_instagram_accounts?fields=id,username,profile_picture_url,followers_count,media_count` *(fallback: `/{client_business_id}/client_instagram_accounts`)* |

### 2.2 Architecture Support Check
- **Reconciled Documentation (`UNIFIED_LOGIN_ARCHITECTURE.md`):** **Supported** — explicitly models `config_id`, `GET /v27.0/oauth/access_token`, `client_business_id`, and `BISU` tokens.
- **Un-updated Legacy Docs (`API_SPEC.md` §2.2, `INSTAGRAM_AUTH_ARCHITECTURE.md`):** Still reference `www.instagram.com/oauth/authorize` and `api.instagram.com/oauth/access_token` (must be aligned or noted before implementation).
- **Existing Codebase (`backend/` + `frontend/`):** **Not yet implemented** — missing `META_LOGIN_CONFIG_ID`, `META_*`, `TOKEN_ENCRYPTION_*`, `cryptography` (`requirements.txt`), `TokenVaultService`, Redis OAuth state/rate-limiter, `MetaClient`, auth routers, and `next.config.ts` proxy rewrite.

---

## 3. SUAT Compatibility Assessment (`Login variation: General`, `SUAT`, `Expiration: Never`, `config_id`)

- **Verdict:** **COMPATIBLE WITH MULTI-TENANT SaaS *(Conditionally Verified by Meta Docs; Untested Live)***
- **Why It Works:** Because this setup uses **Facebook Login for Business (`Login variation: General`) with a generated `config_id`** (`response_type=code`), each external customer completing the OAuth dialog causes Meta to issue a **per-client Business Integration System User Access Token (`BISU`)** bound to **that client's own `client_business_id`**, NOT CreatorMitra's internal Business Portfolio.
- **What Is Strictly Prohibited:** Never paste a manually generated static System User token from *Business Settings > System Users* into backend config for SaaS tenant calls — a static SUAT only accesses CreatorMitra's own portfolio assets.
- **Non-Expiring Token (`Expiration: Never`) Compatibility:** Already compatible with PostgreSQL [`oauth_tokens.expires_at`](../../backend/app/models/core.py#L250) (`DateTime(timezone=True), nullable=True`), eliminating 60-day token-expiry breaks while increasing the criticality of encryption-at-rest and revocation hygiene.

---

## 4. Multi-Tenant Isolation & Compatibility Risks

### 4.1 Asset Isolation Architecture Across CreatorMitra Users
1. **Upstream Token Isolation:** Each tenant authenticates via `config_id` to yield their own `client_business_id`-scoped `BISU` token; Tenant A's token cannot access Tenant B's Instagram accounts.
2. **Database Identity & Ownership Anchor:** [`social_accounts`](../../backend/app/models/core.py#L196-L234) binds `owner_user_id FK -> users.id ON DELETE CASCADE` and enforces **`UNIQUE (platform, ig_user_id)`** so two different CreatorMitra tenants cannot claim the same Instagram account.
3. **PostgreSQL `creatormitra_app` RLS (`AD-013`, `NOBYPASSRLS`):**
   - `social_accounts`: `owner_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid`
   - `oauth_tokens`: `EXISTS (SELECT 1 FROM public.social_accounts sa WHERE sa.id = oauth_tokens.social_account_id AND sa.owner_user_id = app.current_user_id)`
   - Enforced per-transaction via `set_config('app.current_user_id', :uid, true)` (pool-safe across Supavisor).

### 4.2 Multi-Tenant & Lifecycle Risks Identified
1. **Solo Creator Portfolio Friction (`T3` Risk — Unverified Live):** Unified Login requires a client Business Portfolio (`client_business_id`). Standalone IG Creators without a prior Business Portfolio must be tested in Development Mode to verify consent/portfolio creation UX.
2. **Empty Asset Selection (`{"data": []}`):** If a user skips/unchecks asset selection during Meta login, `owned_instagram_accounts` returns `[]`. Callback logic must abort before creating `users` / `oauth_tokens` rows (`/login?error=no_instagram_account_selected`).
3. **Multiple IG Accounts per Portfolio (`1:N`):** A client with `>= 2` IG accounts inside `client_business_id` requires deterministic primary selection or user account-picker handling mapped cleanly to `social_accounts`.
4. **High-Impact Non-Expiring Token (`Expiration: Never`):** Compromised tokens never auto-expire; requires `MultiFernet` `TokenVaultService`, zero plaintext exposure, and full upstream + local revocation handling.
5. **App Review Not Implied:** Generating a `config_id` does **not** grant **App Review (`Advanced Access`)**; non-tester public users remain blocked (`Development Mode`), and **`instagram_manage_insights`** remains unapproved and unverified via live API requests.

---

## 5. Token Encryption, Storage, Revocation & Disconnection Check

| Control | Verified Current State (`0003` + Stage `4.3.0.2`) | Identified Gaps Requiring Attention in Stage `4.3` |
| :--- | :--- | :--- |
| **Token Encryption (`MultiFernet`)** | `oauth_tokens.encrypted_access_token` & `encryption_key_version` exist in DB; design specified in `UNIFIED_LOGIN_ARCHITECTURE.md`. | Add `cryptography` to `requirements.txt`, implement `TokenVaultService` (`TOKEN_ENCRYPTION_KEYS`), and add startup validators (`Stages 4.3.1–4.3.2`). |
| **Storage (`Never` Expiry)** | `oauth_tokens.expires_at` is `NULL`able; `oauth_tokens` is 1:1 `CASCADE` with `social_accounts` under `creatormitra_app` RLS. | Add nullable indexed **`client_business_id`** and **`meta_app_scoped_user_id`** on `social_accounts` in future `0004` migration for webhook correlation. |
| **Revocation & Webhooks** | `user_sessions` revocation (`SessionService`) and `handle_meta_deauthorize(p_ig_user_id)` exist. | 1. Add `handle_business_integration_uninstall(p_client_business_id)` for Meta Business Suite uninstalls (`business_integration_uninstall` webhook).<br>2. Verify `UD-12` (`signed_request.user_id` App-Scoped ID vs `ig_user_id`) so `handle_meta_deauthorize` & narrow `0004` `handle_meta_data_deletion` match the exact ID sent by Meta. |
| **Account Disconnection (`POST /instagram/disconnect`)** | Specified to clear/revoke `oauth_tokens`, set `connection_status='disconnected'`, revoke all `user_sessions`, and clear cookies. | Consider also calling Meta Graph permission/token revocation endpoint (in addition to wiping local ciphertext) because `Expiration: Never` tokens remain valid upstream until revoked. |

---

## 6. Missing Meta Dashboard Configurations

1. **Valid OAuth Redirect URI:** Register exact HTTPS URI (e.g., `https://localhost:3000/api/v1/auth/instagram/callback` or tunnel URI for dev; `https://app.creatormitra.com/api/v1/auth/instagram/callback` for prod) under *Facebook Login for Business -> Settings*.
2. **Login URL / App Domain Configuration:** Ensure app domain and HTTPS login/callback settings align with `AD-014`.
3. **Development Mode Tester Accounts:** Add Professional **Creator** (especially solo Creator without prior Business Portfolio) and **Business** Tester accounts and confirm Tester invite acceptance.
4. **Webhooks Callback URL, Verify Token & Subscriptions:** Configure HTTPS webhook URL + verify token for **`business_integration_uninstall`** (integration lifecycle), **`deauthorize`** / **`data-deletion`** `signed_request` URLs, and later `comments` / `messages` (`Proposed Module 13`).
5. **Meta App Review (`Advanced Access`) & Legal URLs:** Submit for `instagram_basic`, `instagram_manage_insights`, `instagram_manage_messages`, and `instagram_manage_comments`, plus Business Verification (if requested) and live HTTPS Privacy Policy, Terms of Service, and Data Deletion Status URL.

---

## 7. Recommended Next Action

1. **Configure Meta Dashboard Redirect URI & Dev Tester Accounts First:** Register your development HTTPS callback URI (`https://<dev-https-origin>/api/v1/auth/instagram/callback`) and add at least one solo Creator + one Business Tester account in Meta Dashboard (still in Development Mode).
2. **Authorize Stage `4.3.1`–`4.3.5` + Frontend Proxy Rewrite (`4.3.9` minimal `/api/v1/*` proxy):** Implement `cryptography` + config (`META_LOGIN_CONFIG_ID`), `TokenVaultService`, Redis state/rate limits, Unified Login `MetaClient` (`dialog/oauth?config_id=...` -> `graph.facebook.com/v27.0/oauth/access_token` -> `/me?fields=client_business_id` -> `/{client_business_id}/owned_instagram_accounts`), and `/auth/instagram/start|callback`.
3. **Execute Live Development Mode Smoke Verification (`TC-UL-01`–`03`, `T3` Solo Creator, & Live `instagram_manage_insights` API Request):** Empirically confirm `client_business_id`, solo Creator UX, `UD-12` `signed_request` ID format, and live Insights API fields before authorizing `0004` migration (`Stage 4.3.8`) and Phase 7 App Review.
