# CreatorMitra — Instagram-Exclusive Authentication Architecture

**Document ID:** `CM-META-002`  
**Phase:** Phase 3-AUTH — Authentication & Meta Login Architecture  
**Primary References:** [`DECISIONS.md`](../03-architecture/DECISIONS.md) (`AD-011`, `AD-005`, `AD-008`–`AD-010`), [`META_INTEGRATION_ARCHITECTURE.md`](./META_INTEGRATION_ARCHITECTURE.md), [`API_SPEC.md`](../03-architecture/API_SPEC.md), [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md), [`SECURITY.md`](../04-engineering/SECURITY.md)  
**Verification Basis:** Verified against official Meta for Developers documentation (`developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login`)  
**Status:** Approved Architecture Specification (Pre-Implementation Documentation)

---

## 1. Architectural Mandate ("Continue with Instagram" Only)

Per the final Phase 3-AUTH product decision (`AD-011`):
- **Single User-Facing Auth Entry:** The **only** user-facing authentication action in CreatorMitra is **"Continue with Instagram"**.
- **Eliminated Auth Paths:** Email/password signup, email verification, password reset, username/password login, Google OAuth, and all other social logins are **removed** from MVP and `Phase 3-AUTH`.
- **Two Strictly Separate Token Layers:**
  1. **CreatorMitra Application Session Layer:** Custom FastAPI-issued short-lived `HS256` JWT (`cm_access_token` HttpOnly cookie) + rotating opaque refresh token (`cm_refresh_token` HttpOnly cookie, SHA-256 hashed in PostgreSQL `user_sessions`), paired with double-submit CSRF (`cm_csrf_token` + `X-CSRF-Token`).
  2. **Meta Upstream OAuth Layer:** Encrypted Instagram User access tokens stored strictly server-side in `oauth_tokens` (`Fernet` / AES-GCM via `OAUTH_TOKEN_ENCRYPTION_KEY`). Neither `META_APP_SECRET` nor Instagram access tokens are ever exposed to the browser, stored in cookies, or logged.
- **Database Infrastructure:** Managed PostgreSQL via **Supabase** (`public` schema only) accessed through **SQLAlchemy 2.x** and **Alembic** (`AD-012`). **Supabase Auth is not used.**
- **Account Eligibility Constraint:** Meta's **Instagram API with Instagram Login** supports **Instagram Professional accounts (Creator and Business)** only. Personal Instagram accounts are unsupported by Meta's official Graph/Instagram Login APIs and cannot authenticate or pull Insights.

---

## 2. End-to-End OAuth 2.0 Authorization Flow

CreatorMitra targets Meta's official **Instagram API with Instagram Login** (`www.instagram.com` / `api.instagram.com` / `graph.instagram.com`), which does not require users to link a Facebook Page.

```mermaid
sequenceDiagram
    autonumber
    actor Creator as Creator Browser (Next.js)
    participant API as FastAPI Backend (/api/v1/auth/instagram/*)
    participant Redis as Redis (OAuth State Store)
    participant Meta as Meta / Instagram OAuth & Graph API
    participant DB as PostgreSQL (Supabase / Local)

    Creator->>API: GET /api/v1/auth/instagram/start
    API->>API: Check Origin/Referer; generate random state (32+ bytes) & browser nonce
    API->>Redis: SET oauth:state:{state_hash} = { nonce_hash, next_path, created_at } (TTL 600s)
    API-->>Creator: 302 Redirect to https://www.instagram.com/oauth/authorize + Set HttpOnly cm_oauth_state cookie
    Creator->>Meta: Creator logs into Instagram & approves scopes
    Meta-->>Creator: 302 Redirect to META_REDIRECT_URI?code=...&state=... (may append #_)
    Creator->>API: GET /api/v1/auth/instagram/callback?code=...&state=... (with cm_oauth_state cookie)
    API->>Redis: GETDEL oauth:state:{state_hash} (atomic single-use fetch & delete)
    API->>API: Constant-time verify state existed & nonce matches cm_oauth_state cookie
    API->>API: Strip trailing "#_" from code if present
    API->>Meta: POST https://api.instagram.com/oauth/access_token (client_id, client_secret, code, redirect_uri)
    Meta-->>API: { access_token (1h short-lived), user_id }
    API->>Meta: GET https://graph.instagram.com/access_token?grant_type=ig_exchange_token&client_secret=...&access_token=...
    Meta-->>API: { access_token (~60d long-lived), token_type, expires_in }
    API->>Meta: GET https://graph.instagram.com/me?fields=id,user_id,username,account_type&access_token=...
    Meta-->>API: { id, user_id, username, account_type }
    API->>API: Verify account_type IN ("MEDIA_CREATOR", "BUSINESS", "creator", "business")
    API->>DB: Lookup social_accounts by (platform="instagram", ig_user_id)
    alt First-Time Signup
        API->>DB: Tx: Create users + user_roles("creator") + social_accounts + encrypted oauth_tokens
    else Returning User Login
        API->>DB: Tx: Verify users.is_active & deleted_at IS NULL; update social_accounts & upsert oauth_tokens
    end
    API->>DB: Create UserSession (SHA-256 refresh hash, token_family_id)
    API-->>Creator: 302 Redirect to /dashboard with HttpOnly cm_access_token, cm_refresh_token & cm_csrf_token (clear cm_oauth_state)
```

### Verified Meta Endpoint Specifications (`developers.facebook.com`)

| Step | Endpoint | Method | Required Parameters / Notes |
| :--- | :--- | :--- | :--- |
| **1. Authorization Prompt** | `https://www.instagram.com/oauth/authorize` | `GET` | `client_id` (`META_APP_ID`), `redirect_uri` (`META_REDIRECT_URI`, exact match), `response_type=code`, `scope` (comma-separated: `instagram_business_basic,instagram_business_manage_insights`), `state` |
| **2. Short-Lived Exchange** | `https://api.instagram.com/oauth/access_token` | `POST` (`form-urlencoded`) | `client_id`, `client_secret` (`META_APP_SECRET`), `grant_type=authorization_code`, `redirect_uri`, `code` (strip any trailing `#_` before sending). Returns short-lived token (1h TTL) + `user_id`. |
| **3. Long-Lived Exchange** | `https://graph.instagram.com/access_token` | `GET` | `grant_type=ig_exchange_token`, `client_secret` (`META_APP_SECRET`), `access_token` (short-lived). Returns long-lived token (~60 days, `expires_in` seconds). |
| **4. Profile & Eligibility Read** | `https://graph.instagram.com/me` | `GET` | `fields=id,user_id,username,account_type`, `access_token`. Confirms canonical `user_id`/`username`/`account_type` and effective permissions via `/me/permissions` or metadata if needed. |
| **5. Long-Lived Refresh** | `https://graph.instagram.com/refresh_access_token` | `GET` | `grant_type=ig_refresh_token`, `access_token` (long-lived, must be >= 24h old and not yet expired). Extends expiry (~60 days). |

> **Important ID Alignment Check (`UD-12`):** Meta's short-lived token response returns an app-scoped `user_id`, while `graph.instagram.com/me` returns both `id` and `user_id` depending on API version. Before coding Phase 3-AUTH, inspect both fields against `Own Test Account` and store the canonical Meta-consistent `ig_user_id` (plus note whether `deauthorize` `signed_request` sends the same ID) so returning logins and Meta webhooks always match the same `social_accounts` row.

---

## 3. First-Time Signup vs. Returning-User Login

CreatorMitra resolves user identity deterministically from the verified server-side Instagram profile rather than any client-supplied payload:

1. **Identity Key:** `(platform = 'instagram', ig_user_id)` on `social_accounts` (`UNIQUE(platform, ig_user_id)`).
2. **First-Time User (`social_accounts` row does not exist):**
   - Executed in a single PostgreSQL transaction:
     1. Create `users` row (`auth_provider = 'instagram'`, `email = NULL`, `is_active = TRUE`, `deleted_at = NULL`).
     2. Create `user_roles` row: assign `role = 'admin'` **only** if `ADMIN_IG_USER_IDS` matches the verified server-side owner `ig_user_id` (`AD-015`, backed by planned `uq_user_roles_single_admin`); **all other accounts** (including Meta App Admin/Developer/Tester accounts not matching the owner ID and public users) receive the confirmed normal user role (`'user'` for planned migration `0003`; `0002` retains `'creator'` until `0003` executes).
     3. Create `social_accounts` row (`owner_user_id = user.id`, `platform = 'instagram'`, `ig_user_id`, `username`, `account_type`, `connection_status = 'connected'`, `granted_scopes`, `last_synced_at = NULL`).
     4. Encrypt long-lived token via `OAUTH_TOKEN_ENCRYPTION_KEY` and insert `oauth_tokens` (`encryption_key_version`, `revoked_at = NULL`, `expires_at = NOW() + expires_in`).
     5. Create `user_sessions` row (`token_family_id`, `SHA-256(refresh_token)`, `expires_at`).
3. **Returning User (`social_accounts` row exists for `ig_user_id`):**
   - Look up linked `User` via `social_accounts.owner_user_id`.
   - Reject with `403 ACCOUNT_DISABLED` / `403 ACCOUNT_DELETED` if `user.is_active == False` or `user.deleted_at IS NOT NULL`.
   - Update `social_accounts.username`, `account_type`, `granted_scopes`, and set `connection_status = 'connected'` (restores previously disconnected accounts cleanly when re-authorized).
   - Overwrite `oauth_tokens.encrypted_access_token`, reset `revoked_at = NULL`, update `expires_at`.
   - Create a fresh `user_sessions` row and issue fresh application cookies.
4. **No Duplicate Accounts:** The database `UNIQUE(platform, ig_user_id)` constraint guarantees repeated clicks on "Continue with Instagram" can never create duplicate `users` records, even under concurrent callback retries.

---

## 4. State, Login-CSRF & API CSRF Protection (`AD-010`)

### 4.1 OAuth Flow Login-CSRF, Redis State & Callback Validation
To prevent Login CSRF (an attacker tricking a victim's browser into completing the attacker's OAuth callback code) and authorization-code replay:
1. `/api/v1/auth/instagram/start` requires an active Redis connection (**fail closed `503`** if Redis is unreachable so state verification can never be bypassed) and generates:
   - Cryptographic `state` (`secrets.token_urlsafe(32)`),
   - Cryptographic `state_nonce` (`secrets.token_urlsafe(32)`).
2. Backend stores `SHA-256(state)` as the Redis key `cm:oauth:state:{state_hash}` with JSON payload `{ "nonce_hash": SHA-256(state_nonce), "next_path": sanitized_path, "created_at": utc_iso }` and **TTL = 600 seconds (10 minutes)**.
3. Backend sets a short-lived `HttpOnly`, `Secure=cookie_secure`, `SameSite=Lax`, `Path=/api/v1/auth/instagram` cookie `cm_oauth_state` containing `state_nonce`. *(Note: `SameSite=Lax` is required so the cookie is sent on the top-level GET redirect returning from `www.instagram.com`; same-origin Next.js proxy or same-site parent domain per `AD-014` avoids cross-site cookie blocking.)*
4. On `/api/v1/auth/instagram/callback`:
   - Atomically consume `cm:oauth:state:{SHA-256(state)}` from Redis (`GETDEL` or Lua get+del) — guaranteeing strict **single-use** semantics and replay rejection (fail closed `503` if Redis is unavailable).
   - Verify `cm_oauth_state` cookie is present and `hmac.compare_digest(SHA-256(cookie_nonce), stored_nonce_hash)` succeeds.
   - Clear `cm_oauth_state` cookie immediately regardless of success or failure.
   - Strip trailing `#_` appended by Meta from `code` if present, then exchange via `httpx.AsyncClient` with bounded timeouts (`10s`).
   - Sanitize `next_path` strictly as a relative internal route (starts with `/` and not `//`, no scheme or backslashes) to prevent open redirects.

### 4.2 Post-Login API CSRF & Single-Origin Edge Proxy (`AD-014`, `AD-010`)
- **Cookie Topology (`AD-014` Approved):** Production serves UI and proxies `/api/v1/*` through Next.js on a single origin (`https://app.creatormitra.com`), and local development mirrors this via relative `NEXT_PUBLIC_API_BASE_URL=/api/v1` and Next.js proxy rewrites over `mkcert` HTTPS. All auth cookies (`cm_access_token`, `cm_refresh_token` scoped to `Path=/api/v1/auth`, `cm_csrf_token`, `cm_oauth_state`) are **host-only** (`COOKIE_DOMAIN` unset) with `SameSite=Lax` and `Secure=true` over HTTPS/prod.
- Once logged in, cookie-authenticated mutations (`/api/v1/auth/refresh`, `/api/v1/auth/logout`, `/api/v1/auth/logout-all`, `/api/v1/instagram/disconnect`, `/api/v1/instagram/sync`, `DELETE /api/v1/me`, future `/uploads/*`, `/ai/*`) must **fail closed** unless:
  1. Request includes a trusted `Origin` (or fallback `Referer` origin if `Origin` is absent; **missing both headers rejects with `403`** on browser cookie mutations) matching `CORS_ORIGINS`, **and**
  2. Double-submit CSRF check passes: non-HttpOnly `cm_csrf_token` cookie matches `X-CSRF-Token` request header via `hmac.compare_digest`.
- Public/Meta machine callbacks (`POST /api/v1/instagram/deauthorize`, `POST /api/v1/instagram/data-deletion`) do **not** use browser cookies or `X-CSRF-Token`; they authenticate via Meta HMAC-SHA256 `signed_request` verification (`encoded_sig.encoded_payload`, strict base64url decode, `algorithm == "HMAC-SHA256"`, `hmac.compare_digest` against `META_APP_SECRET`).

---

## 5. Secure Token Storage & Encryption

| Secret / Credential | Storage Mechanism | Access Scope | Never Permitted |
| :--- | :--- | :--- | :--- |
| **`META_APP_SECRET`** | Environment / AWS Secrets Manager | FastAPI server only (code exchange, long-lived exchange, `signed_request` HMAC) | Frontend bundle, logs, DB, Git |
| **Instagram Access Token** | `oauth_tokens.encrypted_access_token` + `encryption_key_version` (`MultiFernet` / AES-128-CBC + HMAC-SHA256 encrypted with `OAUTH_TOKEN_ENCRYPTION_KEY`) | Decrypted in backend memory solely when calling `graph.instagram.com` (`MetaClient` / `meta_sync`) | Returned in API JSON, stored in JWT/cookies, written to logs |
| **CreatorMitra Access JWT** | `cm_access_token` cookie (`HttpOnly`, `Secure` in prod, `SameSite=Lax`/`None`) | Signed with `JWT_SIGNING_KEY` (`>= 32` chars, `HS256`, `15m` TTL) | `localStorage` / JS access, `localStorage` fallback |
| **CreatorMitra Refresh Token** | `cm_refresh_token` cookie (`HttpOnly`, `Path=/api/v1/auth`) + `SHA-256` hash in `user_sessions.refresh_token_hash` | Validated & rotated by `SessionService` (`14d` TTL) | Plaintext DB storage |

- **Key Rotation & Vault Failure Handling (`MultiFernet`):**
  - **Configuration:** Active encryption key (`OAUTH_TOKEN_ENCRYPTION_KEY`), active key version (`OAUTH_TOKEN_ENCRYPTION_KEY_VERSION`, default `'v1'`), and optional comma-separated legacy keys (`OAUTH_TOKEN_ENCRYPTION_PREVIOUS_KEYS`) initialize `cryptography.fernet.MultiFernet([primary, *previous])`.
  - **Startup Validation:** In `staging`/`production` (and whenever configured in dev), startup fails closed if `OAUTH_TOKEN_ENCRYPTION_KEY` is missing, placeholder, or invalid urlsafe-base64 32-byte Fernet format.
  - **Zero-Downtime Rotation:** New tokens encrypt with `OAUTH_TOKEN_ENCRYPTION_KEY` and persist `oauth_tokens.encryption_key_version`. Legacy rows remain decryptable via `MultiFernet`, and an offline/admin re-encryption task can rotate rows matching `encryption_key_version != current` via `MultiFernet.rotate()` before retiring old keys.
  - **Decryption Failure Handling:** `cryptography.fernet.InvalidToken` never logs ciphertext or secrets; it marks `social_accounts.connection_status = 'revoked'` / sets `oauth_tokens.revoked_at = NOW()` and surfaces an actionable reconnect prompt (`"Continue with Instagram"`) without breaking non-Meta endpoints.

---

## 6. Application Session Lifecycle (`AD-009`)

Application sessions remain **completely independent** from Instagram OAuth token lifetime:
1. **Access JWT (`15 minutes`):** FastAPI dependencies inspect `cm_access_token`, verify signature/expiry/`type == "access"`, and load `Principal(user_id, role)`. Backend endpoints never call Meta Graph API just to authenticate a request.
2. **Refresh Rotation (`14 days`):** `POST /api/v1/auth/refresh` validates `X-CSRF-Token` + `cm_refresh_token`, hashes the refresh token (`SHA-256`), verifies `revoked_at IS NULL` and `expires_at > NOW()` and `users.is_active`, rotates `user_sessions` (`replaced_by_session_id`, `revoked_reason = 'rotated'`) within the same `token_family_id`, and sets fresh `cm_access_token`, `cm_refresh_token`, and `cm_csrf_token` cookies.
3. **Reuse Detection:** Re-presenting any previously rotated or revoked refresh token immediately revokes **every** active session sharing `token_family_id` (`revoked_reason = 'reuse_detected'`), clears auth cookies, and returns `401 SESSION_REUSE_DETECTED`.
4. **Logout:** `POST /api/v1/auth/logout` revokes the current refresh session (`revoked_reason = 'logout'`) and clears auth cookies (`204`). `POST /api/v1/auth/logout-all` revokes all active `user_sessions` for `principal.user_id`.

---

## 7. Instagram Token Refresh & Expiry Handling

Meta long-lived Instagram user tokens expire after approximately **60 days**.
- **Proactive Refresh:** A periodic background job (or pre-sync hook when `oauth_tokens.expires_at - NOW() < 14 days` and `updated_at < NOW() - 24 hours`) calls:
  `GET https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token&access_token={decrypted_token}`
  and updates `encrypted_access_token` and `expires_at`.
- **Expiry / Upstream Revocation Detection:**
  - If refresh fails or any Meta API call returns Meta OAuth error code `190` (expired/invalidated token, password changed on IG, user revoked app in Instagram Settings):
    1. Set `social_accounts.connection_status = 'expired'` (or `'revoked'`).
    2. Set `oauth_tokens.revoked_at = NOW()`.
    3. Halt scheduled `meta_sync` retries for that account (do not spin in retry loops).
  - **User Experience:** Existing valid CreatorMitra `user_sessions` keep working so the user can view already-synced analytics or uploaded data while seeing an actionable **"Reconnect Instagram"** banner (`GET /api/v1/auth/instagram/start`), which refreshes `oauth_tokens` upon re-authorization without losing historical data.

---

## 8. Account Disconnection, Deauthorization & Deletion

Because **"Continue with Instagram"** is the sole authentication mechanism, disconnect/deauthorize and full deletion have distinct semantics:

### 8.1 Disconnect Instagram (`POST /api/v1/instagram/disconnect`)
Triggered by the authenticated user from settings (requires `X-CSRF-Token` + `Origin`):
1. Halts/cancels pending `meta_sync` jobs for the user's `social_accounts` row.
2. Clears/overwrites `oauth_tokens.encrypted_access_token` (or deletes the `oauth_tokens` row / marks `revoked_at = NOW()`) and sets `social_accounts.connection_status = 'disconnected'`.
3. **Revokes all active `user_sessions`** for the user (`revoked_reason = 'instagram_disconnected'`) and clears `cm_access_token`, `cm_refresh_token`, and `cm_csrf_token` cookies (`200 OK`).
4. **Re-entry Behavior:** Historical `creator_profiles`, `media`, `analysis_reports`, and `user_upload` records remain intact until full account deletion; clicking **"Continue with Instagram"** later restores `connection_status = 'connected'` on the existing `users` record.

### 8.2 Meta Deauthorization Callback (`POST /api/v1/instagram/deauthorize`)
Configured in Meta App Dashboard (*Deauthorize Callback URL*). Triggered asynchronously by Meta when a user removes CreatorMitra from **Instagram Settings → Apps and Websites**:
1. Parse form/JSON `signed_request` (`encoded_sig.payload`).
2. Decode `encoded_sig` (base64url) and verify `HMAC-SHA256(payload, META_APP_SECRET)` using constant-time comparison. Reject invalid signatures with `400`/`403`.
3. Extract `user_id` from decoded payload; locate matching `social_accounts` row (`platform='instagram'`, `ig_user_id=str(user_id)`).
4. Set `social_accounts.connection_status = 'revoked'`, purge/revoke `oauth_tokens`, and revoke all active `user_sessions` (`revoked_reason = 'meta_deauthorize'`). Return `200 OK`.

### 8.3 Meta Data Deletion Callback (`POST /api/v1/instagram/data-deletion`) & Account Deletion (`DELETE /api/v1/me`)
Required by Meta Platform Terms and App Review:
- **Via Meta (`POST /api/v1/instagram/data-deletion`):**
  1. Verify `signed_request` HMAC-SHA256 using `META_APP_SECRET`.
  2. Generate unique `confirmation_code` (UUID/short token), record deletion tracking entry (`deletion_requests` or audit record keyed by `confirmation_code`), enqueue/execute cascade purge of user-owned data (`oauth_tokens`, `social_accounts`, `creator_profiles`, `media`, `media_insights`, `media_performance_history`, `audience_insights`, `analysis_reports`, `ai_recommendations`, `content_ideas`, S3 objects, `user_sessions`, `users`).
  3. Return exact Meta-required JSON response:
     ```json
     {
       "url": "https://<app-domain>/data-deletion?code=<confirmation_code>",
       "confirmation_code": "<confirmation_code>"
     }
     ```
  4. Provide public status check `GET /api/v1/instagram/data-deletion/{confirmation_code}` returning sanitized deletion status (`pending` / `completed`) without exposing PII.
- **Via User (`DELETE /api/v1/me`):** Authenticated + `X-CSRF-Token` -> executes the same cascading data purge, revokes all `user_sessions` (`revoked_reason = 'account_deleted'`), clears cookies, returns `202`/`204`.

---

## 9. Error Handling Matrix

| Failure Scenario | Detection Point | Backend Handling & Logging (Zero Secrets) | User-Facing Behavior |
| :--- | :--- | :--- | :--- |
| User clicks "Cancel" on Instagram prompt | Callback `?error=access_denied&error_reason=user_denied` | Log `oauth_denied` without tokens; clear `cm_oauth_state` | Redirect `/login?error=instagram_cancelled` with clear retry message |
| Missing/expired/mismatched `state` or cookie | Callback Redis `GETDEL` / nonce check | Log `oauth_state_invalid`; clear `cm_oauth_state`; reject (`302` to `/login?error=oauth_state_invalid` or `403` JSON for API calls) | Prompt user to click "Continue with Instagram" again |
| **Personal** Instagram account attempted | `/me` returns unsupported/personal `account_type` | Reject cleanly without saving token; log `unsupported_account_type` | Show clear guidance on switching to a free Instagram **Creator** or **Business** account (`AC-IG-01`) |
| `instagram_business_basic` missing or code exchange fails | Token exchange `4xx`/`5xx` or missing basic scope | Log Meta error subcode/request_id only; reject | Redirect `/login?error=instagram_auth_failed` |
| `instagram_business_manage_insights` declined by user | Token/scope check shows `basic` granted without `manage_insights` | Proceed with login (`connection_status='connected'`, `granted_scopes=['instagram_business_basic']`); mark Module 6 unavailable (`availability_status='permission_missing'`) | User enters dashboard; Audience Insights displays explicit "Grant Insights Permission" banner rather than fake zeros (`AD-008`) |
| Meta Tester / App Review block in Development Mode | Non-tester account rejected by Meta before/at OAuth dialog | Handled cleanly via callback error screen & FAQ note | Documented message explaining early access / tester allowlist during pre-review testing |
| Meta API transient `5xx` or rate limit (`200 calls/hr`) | Exchange `/me` HTTP `429`/`5xx` | Bounded retry with backoff on read/sync; immediate safe error on interactive login | Friendly "Instagram temporarily unavailable, please retry" message |
| Inactive / deleted CreatorMitra account | Returning user check on `users` | Reject with `403` / redirect `/login?error=account_unavailable`; do not mint session | Clear support contact message |

---

## 10. Required Meta Permissions & App Review Considerations

| Permission Scope | Required For | Standard Access (Development Mode) | Advanced Access (Production External Users) |
| :--- | :--- | :--- | :--- |
| **`instagram_business_basic`** | **Mandatory for login:** authenticating IG user, reading `ig_user_id`, `username`, `account_type`, profile & media metadata (`Module 1`, `Module 2`) | Works for **Admin / Developer / Tester** Instagram accounts added in Meta App Dashboard | **Requires Meta App Review** (demonstrating live login flow, user benefit, and profile/media use) |
| **`instagram_business_manage_insights`** | **Insights & Demographics:** reading media `views`, `reach`, `saves`, `shares`, and `audience_insights` (`Module 2`, `Module 6`) | Works only for Admin / Developer / Tester Professional accounts | **Requires Meta App Review** + graceful degradation if a user opts out of optional analytics scope (`<100` follower rule still applies) |

### Meta App Review Prerequisites (Production Gate — Phase 7 / Phase 12)
1. **Live Working App:** Reviewers require reproducible test instructions, screencasts showing the full "Continue with Instagram" login -> `/dashboard` -> insights/disconnect flow, and active **Test User / Reviewer** access.
2. **Legal & Compliance URLs (`RSK-10`):** Public HTTPS **Privacy Policy URL**, **Terms of Service URL**, **Data Deletion Callback URL** (`POST /api/v1/instagram/data-deletion`), and **Deauthorize Callback URL** (`POST /api/v1/instagram/deauthorize`).
3. **Business Verification:** Meta may require Business Verification in Meta Business Suite before granting Advanced Access to `instagram_business_manage_insights`.
4. **Zero Unsupported Assumptions:** Even with Advanced Access, accounts under **100 followers** return empty audience demographics/online_followers, and **Personal** Instagram accounts cannot authorize via Instagram API with Instagram Login.

---

## 11. Local Development & HTTPS Callback Strategy

Meta enforces strict HTTPS and exact redirect URI validation for Instagram Login:

1. **Exact Redirect URI Match:** The `META_REDIRECT_URI` sent in `/authorize` and `/oauth/access_token` must match an entry in Meta App Dashboard (*Instagram → API setup with Instagram login → Set up Instagram business login → Redirect URLs*) **byte-for-byte** (including trailing slash rules and port).
2. **Browser OAuth Locally (2 Supported Approaches):**
   - **Option A — Local Trusted HTTPS (`mkcert` / Reverse Proxy) *(Recommended for interactive local coding)*:** Terminate TLS locally (e.g., `https://localhost:3000` or `https://localhost:8000` via `mkcert` + Caddy/Next proxy) and register `https://localhost:.../api/v1/auth/instagram/callback`. Note: Next.js proxy rewriting `/api/v1/*` to `http://backend:8000` keeps frontend and API **same-origin**, eliminating cross-origin cookie friction in development.
   - **Option B — Public HTTPS Tunnel (`ngrok` / Cloudflare Tunnel) *(Required for Meta server-to-server webhooks)*:** Because Meta cannot reach `localhost` to POST `deauthorize` or `data-deletion` `signed_request` payloads, use a stable tunnel URL (e.g. `https://<subdomain>.ngrok-free.app/api/v1/auth/instagram/callback`) during webhook and App Review testing.
3. **Cookie Behavior Locally:**
   - Over local `https://` proxy/tunnel, set `COOKIE_SECURE=true`, `COOKIE_SAMESITE=lax`.
   - Over plain `http://localhost` (automated unit/integration tests and non-OAuth local mock tests only), `COOKIE_SECURE=false`, `COOKIE_SAMESITE=lax`. Production/staging enforces `COOKIE_SECURE=true` fail-closed at startup (`AD-010`).
4. **Isolated Automated Tests:** Automated pytest/integration tests mock `api.instagram.com` / `graph.instagram.com` using `respx`/`httpx.MockTransport` and test real Redis `state` + PostgreSQL `creatormitra_test` transactions + signed `signed_request` verification **without** hitting live Meta APIs.

---

## 9. Phase 4.1 / 4.1.1 Security & Database Alignments (`AD-013`–`AD-015`)

- **Durable Meta Deletion Status (`data_deletion_requests` — Planned):** Store Meta deletion receipts (`confirmation_code`, non-PII keyed hash `ig_user_id_hash = HMAC-SHA256(pepper, ig_user_id)`, `status`, `requested_at`, `completed_at`) in `public.data_deletion_requests` (`0003`) so `GET /api/v1/instagram/data-deletion/{confirmation_code}` remains verifiable via `SECURITY INVOKER` RLS (`app.deletion_confirmation_code`) after user PII deletion without retaining plaintext IG IDs.
- **Dedicated Runtime Role & RLS Isolation (`AD-013` Option B — Planned / Not Yet Active; `REV-04`):**
  - Any new `public` tables introduced by migration `0003` (`social_accounts`, `oauth_tokens`, `data_deletion_requests` — **not yet created**) **must** execute `ALTER TABLE public.<table_name> ENABLE ROW LEVEL SECURITY;` with zero permissive policies for `PUBLIC`/`anon`/`authenticated`/`service_role`.
  - **Migration vs. Runtime Split (Planned Phase 4.2):** `postgres` (`DIRECT_DATABASE_URL`) owns `public` tables and executes Alembic DDL exclusively. FastAPI runtime (`DATABASE_URL`) will transition in Phase 4.2 to `creatormitra_app` (`LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS`, **not yet created**) with `SELECT` ONLY on `user_roles`/`data_sources`, scoped DML on tenant tables (excluding `alembic_version`), transaction-local `SELECT set_config('app.current_user_id', :user_id, true)`, `TO creatormitra_app` RLS policies evaluating `NULLIF(current_setting('app.current_user_id', true), '')::uuid`, and 3 tightened `SECURITY DEFINER` pre-auth helpers (`resolve_or_provision_instagram_user`, `rotate_refresh_session_by_hash`, `handle_meta_deauthorize` — `postgres`-owned, `SET search_path = pg_catalog, public`). Data deletion runs under RLS-scoped `creatormitra_app` (`app.current_user_id`) + async S3 cleanup rather than monolithic `SECURITY DEFINER` deletion. **Application-user RLS isolation is not yet active on the database.**
- **Single Super Admin Guard (`AD-015` — Approved):** `ADMIN_IG_USER_IDS` permits at most one authorized owner `ig_user_id` verified during OAuth callback (planned DB index `uq_user_roles_single_admin`); all other users (including non-owner Meta App Admin/Developer/Tester accounts and public users) receive the confirmed `'user'` role in planned migration `0003` (`0002` retains `'creator'` until `0003` runs). Public onboarding remains **NO-GO** until Meta App Review and legal URLs are finalized.
