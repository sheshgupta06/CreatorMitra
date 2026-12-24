# CreatorMitra — Meta Unified Login Architecture Specification

**Document ID:** `CM-META-006`  
**Phase:** Phase 4.3.0.2 — Unified Login Architecture Reconciliation *(Read-Only Specification)*  
**Primary References:** [`META_UNIFIED_LOGIN_COMPATIBILITY_REPORT.md`](./META_UNIFIED_LOGIN_COMPATIBILITY_REPORT.md), [`UNIFIED_LOGIN_CONFIGURATION_STATUS.md`](./UNIFIED_LOGIN_CONFIGURATION_STATUS.md), [`INSTAGRAM_AUTH_ARCHITECTURE.md`](./INSTAGRAM_AUTH_ARCHITECTURE.md), [`META_INTEGRATION_ARCHITECTURE.md`](./META_INTEGRATION_ARCHITECTURE.md), [`PHASE_4_3_0_OAUTH_READINESS_AUDIT.md`](../04-engineering/PHASE_4_3_0_OAUTH_READINESS_AUDIT.md), [`API_SPEC.md`](../03-architecture/API_SPEC.md), [`MASTER_ROADMAP.md`](../00-project-management/MASTER_ROADMAP.md)  
**Product Scope Preservation:** CreatorMitra remains an **AI-Powered Creator Intelligence & Growth Platform** preserving all **12 original modules** and **12 original phases**. **Comment-to-DM Automation** remains strictly **Proposed Module 13**.

---

## 1. Standalone Instagram Login vs. Meta Unified Login Evaluation

CreatorMitra's earlier auth specs ([`INSTAGRAM_AUTH_ARCHITECTURE.md`](./INSTAGRAM_AUTH_ARCHITECTURE.md), [`PHASE_4_3_0_OAUTH_READINESS_AUDIT.md`](../04-engineering/PHASE_4_3_0_OAUTH_READINESS_AUDIT.md)) targeted standalone **API Setup with Instagram Login** (`graph.instagram.com`), whereas the active Meta Developer App was configured for **Instagram API with Unified Login** (*Facebook Login for Business* `config_id` + System User Access Token model). Official Meta documentation (`developers.facebook.com`) defines the exact architectural differences:

| Dimension | Standalone *Instagram Login* (`CM-META-002` Baseline) | *Instagram API with Unified Login* (`CM-META-006` Reconciled) | Reconciliation Impact on CreatorMitra |
| :--- | :--- | :--- | :--- |
| **Underlying Meta Product** | Business Login for Instagram (`www.instagram.com`) | **Facebook Login for Business (`config_id`)** under *Manage messaging & content on Instagram* | New Meta apps increasingly steer developers to Unified Login; requires **Business Portfolio** owning the Meta App. |
| **OAuth Authorize URL** | `https://www.instagram.com/oauth/authorize` (`scope=instagram_business_basic,...`) | **`https://www.facebook.com/dialog/oauth`** (`client_id`, **`config_id`**, `redirect_uri`, `response_type=code`, `state`) | Replaces hardcoded query `scope` string with dashboard-configured **`config_id`**. |
| **Facebook Page Required?** | No | **No** (user logs in with Instagram or Facebook credentials and selects Business Portfolio + IG account) | Still avoids mandatory Facebook Page linkage, though client Business Portfolio selection introduces solo-creator UX check. |
| **Token Exchange Host & Method** | `POST https://api.instagram.com/oauth/access_token` -> `GET https://graph.instagram.com/access_token` | **`GET https://graph.facebook.com/{META_API_VERSION}/oauth/access_token`** | Single server-side code exchange call directly on `graph.facebook.com`. |
| **Token Type Issued** | Short-lived -> ~60-day **Instagram User Access Token** (requires proactive refresh) | **Business Integration System User Access Token (`BISU` / `SUAT`)** bound to `client_business_id` | Eliminates employee-session fragility; expiration controlled by `config_id` (can be non-expiring; `oauth_tokens.expires_at` is already nullable). |
| **Graph API Host** | `https://graph.instagram.com` | **`https://graph.facebook.com`** | `MetaClient` base URL, `/me`, asset discovery, and Insights/Comments/Messages paths target `graph.facebook.com/{META_API_VERSION}`. |
| **Account Discovery** | Direct `GET /v27.0/me?fields=id,user_id,username,account_type` | `GET /v27.0/me?fields=client_business_id` -> **`/{client_business_id}/owned_instagram_accounts`** *(+ `client_instagram_accounts`)* | Must handle `0` returned accounts (`{"data": []}`) and `> 1` IG accounts inside a single Business Portfolio. |
| **Uninstall / Revoke Signal** | `POST /deauthorize` (`signed_request.user_id`) | Both `signed_request` (`deauthorize`/`data-deletion`) **AND** **`business_integration_uninstall` webhook** (`business_manager_id`) | Must verify whether `signed_request.user_id` sends Facebook App-Scoped ID vs `ig_user_id` (`UD-12`), and support Business Portfolio uninstall cleanup. |

> **Mandatory Static-vs-OAuth Distinction:** A **manually generated static SUAT** from *Business Settings > System Users* accesses only assets in CreatorMitra's own Business Portfolio and **does NOT support multi-user SaaS**. CreatorMitra **must** use the **OAuth `config_id` Business Integration System User Access Token** flow where every independent creator/business authenticates through `dialog/oauth` and yields their own isolated token.

---

## 2. Reconciled Unified Login OAuth & Callback Flow

All CreatorMitra dual-layer principles (`AD-011`, `AD-013`, `AD-014`) remain intact: **"Continue with Instagram"** stays the sole user-facing entry point, Redis single-use `state` + `cm_oauth_state` Login-CSRF protection remain unchanged, and FastAPI session cookies (`cm_access_token`, `cm_refresh_token`, `cm_csrf_token`) stay strictly decoupled from Meta tokens (`oauth_tokens`).

```mermaid
sequenceDiagram
    autonumber
    actor Creator as Creator Browser (app.creatormitra.com)
    participant API as FastAPI Backend (/api/v1/auth/instagram/*)
    participant Redis as Redis (OAuth State Store)
    participant Meta as Meta Unified Login & Graph API (v27.0)
    participant DB as PostgreSQL (creatormitra_app RLS)

    Creator->>API: GET /api/v1/auth/instagram/start?next=/dashboard
    API->>API: Validate relative next_path; generate state (32B) & state_nonce (32B)
    API->>Redis: SET cm:oauth:state:{SHA256(state)} = {nonce_hash, next_path} EX 600
    API-->>Creator: 302 Redirect -> https://www.facebook.com/dialog/oauth?client_id=...&config_id=...&redirect_uri=...&response_type=code&state=... + Set cm_oauth_state cookie
    Creator->>Meta: Authenticates (IG or FB creds), selects Business Portfolio & IG Professional Account(s)
    Meta-->>Creator: 302 Redirect -> META_REDIRECT_URI?code=...&state=...
    Creator->>API: GET /api/v1/auth/instagram/callback?code=...&state=... (with cm_oauth_state cookie)
    API->>Redis: GETDEL cm:oauth:state:{SHA256(state)} (atomic single-use; 503 if Redis down)
    API->>API: hmac.compare_digest(SHA256(cookie_nonce), stored_nonce_hash); always clear cm_oauth_state
    API->>Meta: GET https://graph.facebook.com/v27.0/oauth/access_token?client_id=...&client_secret=...&redirect_uri=...&code=...
    Meta-->>API: { access_token (Business Integration SUAT), token_type, expires_in? }
    API->>Meta: GET https://graph.facebook.com/v27.0/debug_token?input_token={token}&access_token={app_id}|{app_secret}
    Meta-->>API: { data: { type, is_valid, expires_at?, granular_scopes } }
    API->>Meta: GET https://graph.facebook.com/v27.0/me?fields=client_business_id&access_token={token}
    Meta-->>API: { id: app_scoped_user_id, client_business_id }
    API->>Meta: GET https://graph.facebook.com/v27.0/{client_business_id}/owned_instagram_accounts?fields=id,username,... (+ client_instagram_accounts fallback)
    Meta-->>API: { data: [ { id: ig_account_id, username, ... } ] }
    alt 0 accounts returned
        API-->>Creator: 302 Redirect -> /login?error=no_instagram_account_selected (no DB user created)
    else >= 1 IG Professional accounts discovered
        API->>API: Select primary IG account (or handle multi-account selection flow) & encrypt BISU token via TokenVaultService
        API->>DB: Call narrowed SECURITY DEFINER provisioner (p_assign_admin_on_create = ig_account_id in ADMIN_IG_USER_IDS)
        API->>DB: Open tenant transaction (app.current_user_id = user_id) -> SessionService.create_session()
        API-->>Creator: 302 Redirect -> next_path with HttpOnly cm_access_token, cm_refresh_token & cm_csrf_token
    end
```

---

## 3. Business Integration System User Access Token (`BISU`) Handling

1. **Encryption & Key Versioning:**
   - Encrypt the `BISU` token via `TokenVaultService` (`MultiFernet` using `TOKEN_ENCRYPTION_KEYS` and `TOKEN_ENCRYPTION_ACTIVE_KEY_VERSION`) prior to PostgreSQL persistence (`oauth_tokens.encrypted_access_token`, `encryption_key_version`).
   - Plaintext `BISU` tokens are decrypted in backend memory **only** during outbound `graph.facebook.com` API calls and are **never** returned to browsers, placed in JWT claims, or written to structured logs.
2. **Expiration & Token Inspection:**
   - If the code-exchange response has no `expires_in`, treat the configured token as non-expiring and store `expires_at = NULL`; do not infer a finite expiry.
   - If the response includes a valid finite `expires_in`, store its UTC `expires_at`. The account API reports `expired` once that timestamp is reached and requires a fresh Unified Login connection; never send an expired token to Meta.
   - Meta documents the BISU token-management API at `/{client_business_id}/system_user_access_tokens`; it requires `business_management` and `appsecret_proof`. Do not use legacy Instagram refresh endpoints or call this API unless the selected configuration grants the required permission and the flow has been separately verified.
   - Do not claim that Meta revocation is remotely performed by CreatorMitra disconnect. Meta documents that the client can invalidate a BISU token by removing the app under Business Settings -> Integrations -> Connected apps.
3. **Token Validation & Upstream Revocation Handling:**
   - Meta documents client-side BISU invalidation when the client removes the app under *Business Settings -> Integrations -> Connected apps*. A token also stops working if the client moves the Instagram account to another business portfolio. A `business_integration_uninstall` or deauthorization notification is an upstream signal to process, not a server-side revocation call. CreatorMitra disconnect deletes its local encrypted token and unlinks the account; do not claim that this alone revokes the Meta-side token. When a future Meta API request establishes that a token is invalid or expired, stop retrying and prompt reconnection without invalidating unrelated uploaded analytics (`PD-007`).

---

## 4. `client_business_id` & Instagram Asset Discovery

1. **Resolving Client Business Context:**
   - Immediately after exchanging `code`, query `GET https://graph.facebook.com/{META_API_VERSION}/me?fields=client_business_id&access_token={token}`.
   - If `client_business_id` is absent or `/debug_token` shows `type != "SYSTEM_USER"` *(unverified exact string across all `config_id` modes — verify against Tester account in Phase 4.3.0.2+)*, log a sanitized diagnostic code without tokens and handle explicitly according to observed Meta payload.
2. **Querying Business Portfolio IG Edges:**
   - Query `GET https://graph.facebook.com/{META_API_VERSION}/{client_business_id}/owned_instagram_accounts?fields=id,username,profile_picture_url,followers_count,media_count`.
   - If empty (`data == []`), fall back to `GET https://graph.facebook.com/{META_API_VERSION}/{client_business_id}/client_instagram_accounts?fields=id,username,profile_picture_url,followers_count,media_count` (agency/shared assets).
   - **Never** rely solely on `/me/assigned_instagram_accounts`, as official Meta guidance warns it frequently returns `[]` when asset tasks are not explicitly mapped at the user-assignment edge.
3. **Zero-Account & Multi-Account Edge Cases:**
   - **Zero Accounts (`[]`):** Reject login cleanly (`/login?error=no_instagram_account_selected`) with guidance to choose/connect a Professional Instagram asset in the Meta consent prompt.
   - **Multiple Accounts (`len(accounts) > 1`):** Official Unified Login lets a user grant access to `1..N` IG accounts in the same portfolio:
     - **Login Identity Rule (`MVP`):** Provision/resolve using either a single selected account (if 1 returned) or deterministic primary selection during callback + account-selection UI step before saving extra `social_accounts` rows owned by `owner_user_id` *(exact multi-account UX & primary-account resolution must be verified in `MULTI_USER_OAUTH_TEST_PLAN.md`)*.

---

## 5. Multi-Tenant Token Isolation

1. **One `BISU` Token Scope per External Business Portfolio:** Under OAuth `config_id`, Creator A's `BISU` token is tied strictly to Creator A's `client_business_id`; Creator B's `BISU` token is tied strictly to Creator B's `client_business_id`.
2. **PostgreSQL `creatormitra_app` RLS Isolation:**
   - `social_accounts` enforces `owner_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid`.
   - `oauth_tokens` enforces `EXISTS (SELECT 1 FROM public.social_accounts sa WHERE sa.id = oauth_tokens.social_account_id AND sa.owner_user_id = app.current_user_id)`.
   - `creatormitra_app` runs with `NOBYPASSRLS`, guaranteeing Tenant A's queries/workers can never decrypt or access Tenant B's `oauth_tokens`.
3. **Multi-Account Edge Inside Same Tenant (`Optional Future 1:N`):** If one CreatorMitra `owner_user_id` links multiple IG accounts from one `client_business_id`, each `social_accounts` row belongs strictly to that single `owner_user_id`, while `UNIQUE(platform, ig_user_id)` prevents two different CreatorMitra tenants from claiming the same `ig_user_id` simultaneously.

---

## 6. Eventual Database & Configuration Impacts *(Not Yet Implemented — Pre-Stage `4.3.5` / `4.3.8` Assessment)*

No migrations are created or executed in Phase `4.3.0.2`. Inspection against deployed [`0003_instagram_auth_foundation.py`](../../backend/migrations/versions/0003_instagram_auth_foundation.py) identifies three eventual schema items and one config item if Unified Login is permanently adopted:

### 6.1 Proposed Schema Additions (`Future Migration 0004`)

| Table / Function | Current `0003` State | Eventual Unified Login Need | Rationale |
| :--- | :--- | :--- | :--- |
| **`public.social_accounts`** | Has `platform`, `ig_user_id`, `username`, `account_type`, `connection_status`, `granted_scopes`, `last_synced_at` | Add nullable indexed **`client_business_id VARCHAR(128)`** and **`meta_app_scoped_user_id VARCHAR(128)`** | Required so `business_integration_uninstall` webhook (`business_manager_id`) and Facebook `signed_request` (`user_id` App-Scoped ID) can deterministically locate and revoke affected accounts/sessions. |
| **`public.handle_meta_data_deletion`** | *Not yet implemented* (documented in Stage `4.3.0` Section 3.3) | Add narrow `postgres`-owned `SECURITY DEFINER` function matching `ig_user_id` / `meta_app_scoped_user_id` / `client_business_id` | Allows unauthenticated Meta deletion webhook to cascade-delete user data under `creatormitra_app` `NOBYPASSRLS` and persist non-PII `data_deletion_requests` receipt. |
| **`public.handle_business_integration_uninstall`** *(or extend `handle_meta_deauthorize`)* | `handle_meta_deauthorize(p_ig_user_id)` matches `ig_user_id` only | Add `handle_business_integration_uninstall(p_client_business_id TEXT)` (`SECURITY DEFINER`, `SET search_path = pg_catalog, public`, `EXECUTE` to `creatormitra_app`) | Revokes `social_accounts`, `oauth_tokens`, and active `user_sessions` when a client uninstalls via Meta Business Suite (`business_integration_uninstall`). |
| **`public.resolve_or_provision_instagram_user`** | Takes `8` args; does not accept `client_business_id` / `app_scoped_user_id` | Optionally accept `p_client_business_id` & `p_app_scoped_user_id` (or update after provision inside `open_tenant_transaction`) | Note: `creatormitra_app` already holds `UPDATE` on `social_accounts` under `app.current_user_id` RLS, so updating `client_business_id` after `resolve_or_provision` works even without altering the `8`-arg function signature. |

### 6.2 Required Configuration Update (`backend/app/core/config.py`)

- Add **`META_LOGIN_CONFIG_ID`** (`str | None = None`): required in `staging`/`production` (and whenever Unified Login `/start` runs) for `https://www.facebook.com/dialog/oauth?...&config_id=...`.
- Reconcile `META_WEBHOOK_VERIFY_TOKEN` (`str | None = None`): needed for `GET` Meta webhook challenge verification (`Stage 4.3.8` / `Module 13`).

---

## 7. Unresolved Meta Dashboard Configuration Dependencies

All `7` external items below remain **unresolved / unverified** in the Meta Developer Dashboard and block live Unified Login testing:

1. **Confirmation of OAuth `config_id` Mode vs. Static SUAT:** Verify the app has an active *Facebook Login for Business / Unified Login* `config_id` issuing dynamic per-client `BISU` tokens on `/oauth/access_token` (rather than static manual SUAT only).
2. **Valid OAuth Redirect URI:** Register exact HTTPS `META_REDIRECT_URI` under *Facebook Login for Business -> Settings*.
3. **Login URL Configuration:** Confirm exact `dialog/oauth` flow with `config_id` and `response_type=code`.
4. **Missing Insights Permission (`instagram_manage_insights`):** Add `instagram_manage_insights` to the `config_id` scope bundle so `Modules 2, 5, 6` can read live Insights (`views`, `reach`, demographics).
5. **Development Mode Tester Accounts:** Add at least one **solo Creator** account and one **Business** / **multi-account Business Portfolio** as App Testers and verify invite acceptance.
6. **Webhook Callback URL, Verify Token & Field Subscriptions:** Configure HTTPS webhook URL and verify subscriptions for `business_integration_uninstall` (lifecycle), plus `comments` / `messages` when `Proposed Module 13` is built; also configure Deauthorize and Data Deletion `signed_request` URLs.
7. **Meta App Review (`Advanced Access`) & Legal Artifacts:** Required for external onboarding outside Tester allowlists (`Privacy Policy`, `Terms of Service`, live `Data Deletion Status URL`, Business Verification if required by Meta).
