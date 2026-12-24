# CreatorMitra — Meta Unified Login (`SUAT`) Final Compatibility Audit

**Document ID:** `CM-META-010`  
**Audit Date:** `2026-12-13`  
**Verification Basis:** Strictly **current official Meta for Developers documentation** (`developers.facebook.com`) + audited repository architecture  
**Audited Dashboard Configuration:**
- **API:** Meta Instagram API (`Unified Login` / *Facebook Login for Business*)
- **Login Variation:** `General`
- **Access Token:** `System-user access token (SUAT)`
- **Expiration:** `Never`
- **Configuration ID (`config_id`):** Already generated in Meta Dashboard
- **Configured Permissions (`4`):** `instagram_basic`, `instagram_manage_messages`, `instagram_manage_comments`, `instagram_manage_insights` *(configured; not App Review approved or live-API verified)*

**Scope Preservation:** Preserves all **12 original CreatorMitra modules** (`AI-Powered Creator Intelligence & Growth Platform`) and **12 development phases** (`Comment-to-DM Automation` remains **Proposed Module 13**). Zero source code, `.env`, migrations, or Meta Dashboard settings were modified.

---

## Final Verdict: **CONDITIONAL GO**

> **Verdict Rationale:** Official Meta documentation confirms that **Facebook Login for Business (`Login variation: General`, `System-user access token`, `Expiration: Never`, `config_id`)** **supports multi-tenant SaaS** for clients connecting through a **Meta Business Portfolio** via OAuth `Authorization Code` exchange. **However, unconditional `GO` is NOT justified** because: (1) a **Business Portfolio is mandatory** for this token model, leaving standalone Instagram Creators without Business Portfolios unverified (`high UX/drop-off risk`); (2) **`business_management` permission is NOT configured**, creating a verified documentation conflict / likely failure risk on `/{client_business_id}/owned_instagram_accounts` and `/me/assigned_instagram_accounts` asset discovery; and (3) Redirect URL, Tester verification, `v27.0` field parity, and App Review remain unverified live.

---

## 1. Point-by-Point Verification Answers (`Questions 1–9`)

### Q1 & Q2. Does This Exact Configuration Issue a Client-Specific Business Integration SUAT, and Is It Officially Documented?
- **Answer:** **YES *(for Business Portfolio clients using the OAuth Authorization Code grant)***.
- **Official Meta Documentation (`developers.facebook.com/docs/facebook-login/facebook-login-for-business/`):**
  - When **Facebook Login for Business** is configured with **Login variation: `General`**, **Access token: `System-user access token`**, and a **`config_id`**, it uses the **Authorization Code grant only** (`response_type=code`).
  - Exchanging that authorization `code` server-side at `GET https://graph.facebook.com/{version}/oauth/access_token` returns a **Business Integration System User access token** *(Meta's official documentation terminology)* associated with **that external client's Business Portfolio**, NOT CreatorMitra's own portfolio and NOT a single human employee session.
  - **Strict Boundary Reminder:** Generating a static SUAT manually inside *Meta Business Settings > System Users* only accesses CreatorMitra's own internal portfolio and is **not** multi-tenant. Only dynamic OAuth `config_id` code exchange yields per-client tokens.

### Q3. Is a Business Portfolio Mandatory for Every User Selecting `System-user access token`?
- **Answer:** **YES.**
- **Official Meta Documentation Fact:** A Business Integration System User access token **belongs strictly to the client's Meta Business Portfolio** (`client_business_id`), and Meta's Unified Login flow enforces connecting Instagram assets through a Business Portfolio context.

### Q4. Can a Creator Instagram Professional Account *Without* a Business Portfolio Complete Onboarding?
- **Answer:** **UNVERIFIED — High Blocker / Drop-Off Risk.**
- Official Meta documentation does **not** document standalone `SUAT` issuance without a Business Portfolio. Under Facebook Login for Business (`System-user access token`), an individual Instagram Creator who does not already have a Meta Business Portfolio (or Facebook account linked to manage a Business Portfolio) either must create/select a Business Portfolio during the Meta login flow or cannot complete `SUAT` binding cleanly.
- This **must be tested empirically** with a solo Instagram Creator Tester account (`T3`) before relying on `SUAT` as CreatorMitra's sole onboarding flow.

### Q5. Can a User with Multiple Instagram Accounts Select the Correct Account?
- **Answer:** **YES in the Meta consent UI *(subject to asset discovery permissions passing)*, requires app-side selection handling.**
- During the Facebook Login for Business consent flow, the client chooses their Business Portfolio and specific Instagram Professional account(s) to assign.
- If discovery returns multiple IG accounts (`>= 2`), CreatorMitra's callback/onboarding flow must handle multi-account choice cleanly before binding `social_accounts` (`UNIQUE(platform, ig_user_id)`).

### Q6 & Q7. Is the `client_business_id` Discovery Flow Supported for This Token Type, and Are `v27.0` Endpoints & Fields Valid?
- **Answer:** **PARTIALLY VERIFIED — Critical Permission Gap Found (`business_management`).**
  1. **`GET https://graph.facebook.com/v27.0/oauth/access_token`** (`client_id`, `client_secret`, `redirect_uri`, `code`): **Verified valid** in `v27.0` (Meta's latest Graph API version, released Nov 4, 2026).
  2. **`GET https://graph.facebook.com/v27.0/me?fields=client_business_id`**: **Verified supported** for Business Integration System User tokens.
  3. **`GET https://graph.facebook.com/v27.0/{client_business_id}/owned_instagram_accounts` (and `/me/assigned_instagram_accounts`):**
     - **CRITICAL CONFLICT FOUND:** Official `developers.facebook.com` documentation states **`/{business-id}/owned_instagram_accounts` requires the `business_management` permission** (and developer reports confirm that omitting `business_management` from a Facebook Login for Business `config_id` causes `/me/assigned_instagram_accounts` and `/debug_token` `granular_scopes` `target_ids` to return empty `[]`).
     - CreatorMitra's current `4` configured permissions (`instagram_basic`, `instagram_manage_messages`, `instagram_manage_comments`, `instagram_manage_insights`) **do NOT include `business_management`**.
     - Therefore, **Instagram account discovery using those 4 permissions alone is UNVERIFIED and likely blocked** without either testing an alternative supported discovery call (e.g., checking whether `debug_token` `target_ids` or `/me/accounts` works without `business_management`) OR adding `business_management` to the `config_id` bundle!
  4. **Node Fields in `v27.0`:**
     - `id`, `username`, `profile_picture_url`, `followers_count`, `media_count` are standard Graph API `IGUser` fields in `v27.0`.
     - **Do NOT assume `account_type` parity:** `account_type` (`MEDIA_CREATOR` / `BUSINESS`) is documented on `graph.instagram.com/me` (standalone Instagram Login), whereas its availability on `graph.facebook.com/v27.0/{ig-id}` is **unverified** (`social_accounts.account_type` is nullable in `0003`, avoiding breakage if absent).

### Q8. Does This Flow Support Independent Client Asset Isolation in a Multi-Tenant SaaS?
- **Answer:** **YES *(for OAuth-generated per-client Business Integration tokens)***, reinforced by CreatorMitra's existing PostgreSQL architecture:
  - Client A's token belongs solely to Client A's `client_business_id`; Client B's token belongs solely to Client B's `client_business_id`.
  - CreatorMitra isolates stored records via `social_accounts (UNIQUE(platform, ig_user_id))` + `creatormitra_app` (`NOBYPASSRLS`) `owner_user_id` RLS + `MultiFernet` per-row encrypted `oauth_tokens`.
  - *Note:* `0003` `social_accounts` does not yet store `client_business_id` or `meta_app_scoped_user_id` (recommended for `0004` to support `business_integration_uninstall` & `signed_request` revocation cleanly).

### Q9. Officially Supported Alternative Configurations (If `SUAT` Fails or Hurts Solo Creators)
1. **Primary Recommended Alternative for Standalone Creators (`Zero Business Portfolio Required`):**
   - **Instagram API with Instagram Login (*Business Login for Instagram*, `graph.instagram.com`):** Supports Instagram Professional (`Creator` & `Business`) accounts **without a Business Portfolio and without a Facebook Page**, issuing a **60-day refreshable Instagram User Access Token** via `www.instagram.com/oauth/authorize` -> `api.instagram.com/oauth/access_token` -> `graph.instagram.com/access_token` -> `graph.instagram.com/v27.0/me` using `instagram_business_basic`, `instagram_business_manage_insights` (and optionally `instagram_business_manage_comments`, `instagram_business_manage_messages`).
   - *Operational caveat:* Meta steers newer apps toward Unified Login under *Manage messaging & content on Instagram*, so verify in the Meta App Dashboard whether standalone *API setup with Instagram login* can be enabled alongside/instead of Unified Login for your App ID.
2. **Secondary Alternative Inside Unified Login (`Facebook Login for Business`):**
   - Switch or add a `config_id` with **Access token: `User access token`** (Authorization Code grant) — tied to the individual user rather than a Business Portfolio System User, though still bound to Facebook Login for Business asset consent (must be tested with `T3`).

---

## 2. Strict Separation of Evidence (`Q10`)

| Category | Exact Verified / Unverified Items |
| :--- | :--- |
| **1. Officially Documented Facts** | • Facebook Login for Business `Login variation: General` + `System-user access token` uses **Authorization Code grant only** and issues a **Business Integration System User access token** bound to the client's **Business Portfolio** (`Expiration: Never` supported).<br>• A **Business Portfolio is required** for this token model.<br>• Code exchange is `GET https://graph.facebook.com/v27.0/oauth/access_token`; `GET /v27.0/me?fields=client_business_id` retrieves the portfolio ID.<br>• `GET /{business-id}/owned_instagram_accounts` **requires `business_management`**.<br>• **API Setup with Instagram Login (`graph.instagram.com`)** supports Professional Creators **without** a Business Portfolio or Facebook Page using 60-day refreshable User Access Tokens.<br>• Graph API `v27.0` is current (released Nov 4, 2026); `instagram_manage_insights` requires App Review (`Advanced Access`) for public users. |
| **2. Engineering Assumptions Made Earlier *(Must Validate)*** | • Assumed `/{client_business_id}/owned_instagram_accounts` and `/debug_token` `target_ids` would return the IG account ID cleanly with only the 4 Instagram scopes (`instagram_basic`, `instagram_manage_insights`, `instagram_manage_messages`, `instagram_manage_comments`) without `business_management`.<br>• Assumed standalone Instagram Creators (`T3`) can smoothly create or use a Business Portfolio inline during Unified Login without prohibitive abandonment. |
| **3. Unverified Claims *(Do Not Rely On Until Tested)*** | • That a **Creator** account without an existing Business Portfolio can complete Unified Login `SUAT` onboarding using only Instagram credentials.<br>• Exact payload of `/debug_token` (`granular_scopes.target_ids`), `/{client_business_id}/owned_instagram_accounts`, and `IGUser` fields (`account_type`) when `business_management` is omitted.<br>• Whether `signed_request.user_id` (deauthorize/deletion) emits the Facebook App-Scoped ID (`me.id`) or the IG account ID (`UD-12`), and whether `instagram_manage_insights` returns metrics cleanly on `graph.facebook.com/v27.0/{ig-id}/insights` for the configured `config_id`. |
| **4. Live Development Mode Tests Still Required** | 1. Execute `dialog/oauth?config_id=...&response_type=code` -> `/v27.0/oauth/access_token` -> `/v27.0/debug_token` -> `/v27.0/me?fields=client_business_id` with an authorized **Tester** account.<br>2. Test IG asset discovery (`owned_instagram_accounts` vs `assigned_instagram_accounts` vs `debug_token` `target_ids`) **both without and (if empty/403) with `business_management`**.<br>3. Run solo Creator **without Business Portfolio (`T3`)** consent test.<br>4. Run multi-account Business Portfolio (`T4`) selection test.<br>5. Execute one live `instagram_manage_insights` Graph API call (`views`, `reach`) on a Tester Professional account.<br>6. Trigger `business_integration_uninstall` & `deauthorize` webhook test (`UD-12` ID parity). |

---

## 3. Recommended Safest Onboarding Strategy for CreatorMitra

Adopt a **Verified Two-Gate Strategy** that protects CreatorMitra's core **12 modules** (`AI-Powered Creator Intelligence & Growth Platform`) without blocking development:

1. **Immediate Pre-Code Gate (`Development Mode Diagnostic with `config_id`):**
   - Configure the HTTPS Redirect URI and add two Tester accounts (`Business Portfolio` + `Solo IG Creator without Business Portfolio`) in Meta Dashboard.
   - Test whether the current `config_id` (4 Instagram scopes) can discover the IG Account ID via `debug_token` / `/me/assigned_instagram_accounts` / `owned_instagram_accounts`, **or whether `business_management` is required**, and test whether the solo Creator can onboard without friction.
2. **Routing Decision Based on Empirical Result:**
   - **If Solo Creators complete Unified Login smoothly AND asset discovery succeeds** (either directly or after adding `business_management`): Keep **Unified Login (`config_id` BISU)** as the single Meta OAuth backend (`UNIFIED_LOGIN_ARCHITECTURE.md`), and extend `0004` with `client_business_id` + `meta_app_scoped_user_id`.
   - **If Solo Creators without Business Portfolios hit a hard blocker or high friction:** Enable **Standalone Instagram Login (`API setup with Instagram login`, `graph.instagram.com`)** as the primary **"Continue with Instagram"** onboarding flow for independent Creators (requiring zero Business Portfolio / Facebook Page), while keeping **Unified Login (`config_id` BISU)** as an optional Business Portfolio / Agency / **Proposed Module 13** connection mode behind CreatorMitra's `MetaClient` abstraction.
3. **Zero-Friction Core Intelligence Fallback (`Phase 4` `user_upload`):**
   - Regardless of Meta App Review timelines or Business Portfolio friction, ship **`Phase 4` CSV/JSON upload (`user_upload`) + labeled `synthetic_demo`** cleanly so every creator immediately gets full value from `Modules 1, 3, 4, 5, 7, 8`.

---

**Audit complete (`CONDITIONAL GO`). Zero source code, migrations, `.env` variables, or Meta Dashboard settings modified.**

## Documentation Cross-check Correction — 2026-12-17

The official [Unified Login Get Started guide](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/get-started) documents `GET /me/assigned_instagram_accounts?fields=id,username` and states that this endpoint requires `instagram_basic`. The audited configuration above includes `instagram_basic`; therefore, the audit's claim that `business_management` is likely required for this discovery endpoint is not established by the official Unified Login guide.

Meta separately documents `business_management` as required for `/{client_business_id}/system_user_access_tokens`, its BISU token-management API. Do not add `business_management` solely for account discovery. Actual account access still requires verification with the selected configuration and an authorized development-mode account.
