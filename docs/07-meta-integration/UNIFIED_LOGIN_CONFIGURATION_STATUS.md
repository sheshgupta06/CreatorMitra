# CreatorMitra — Meta Instagram API with Unified Login Configuration Status

**Document ID:** `CM-META-004`  
**Status Date:** `2026-12-13`  
**Primary References:** [`INSTAGRAM_AUTH_ARCHITECTURE.md`](./INSTAGRAM_AUTH_ARCHITECTURE.md), [`META_INTEGRATION_ARCHITECTURE.md`](./META_INTEGRATION_ARCHITECTURE.md), [`PHASE_4_3_0_OAUTH_READINESS_AUDIT.md`](../04-engineering/PHASE_4_3_0_OAUTH_READINESS_AUDIT.md), [`OVERALL_PROJECT_STATUS.md`](../00-project-management/OVERALL_PROJECT_STATUS.md), [`OVERALL_IMPLEMENTATION_ROADMAP.md`](../00-project-management/OVERALL_IMPLEMENTATION_ROADMAP.md)  
**Security Rule:** Record configuration metadata, scope boundaries, and verification gaps only. Never record credentials, client secrets, or token strings.

---

## 1. Recorded Meta App Configuration Snapshot

The project owner reported the following newly configured Meta Developer Dashboard setup:

| Setting / Dimension | Recorded State (`2026-12-13`) | Notes |
| :--- | :--- | :--- |
| **Configured Meta Product Path** | **Meta Instagram API with Unified Login** | Differs from earlier [`INSTAGRAM_AUTH_ARCHITECTURE.md`](./INSTAGRAM_AUTH_ARCHITECTURE.md) baseline (`Instagram API with Instagram Login` without SUAT). |
| **Token Mechanism Configured** | **System User Access Token (SUAT)** | Configured token type on the Meta side. **Multi-user SaaS compatibility is UNVERIFIED until tested.** |
| **Selected Permissions (`4`)** | 1. `instagram_basic`<br>2. `instagram_manage_messages`<br>3. `instagram_manage_comments`<br>4. `instagram_manage_insights` *(configured; not yet approved or API-verified)* | Selected in Meta Unified Login setup; none have Advanced Access App Review approval yet, and `instagram_manage_insights` has **not yet been verified through an actual API request**. |
| **Product Scope Preservation** | **Unchanged (`Modules 1–12` intact)** | CreatorMitra remains an **AI-Powered Creator Intelligence & Growth Platform**. **Comment-to-DM Automation** is tracked solely as optional **Proposed Module 13**. |

---

## 2. Architecture & Compatibility Gaps Requiring Verification

Before writing Stage `4.3.1+` OAuth code against this configuration, four technical facts must be verified empirically in Meta Development Mode:

### 2.1 Multi-User SaaS Compatibility (`SUAT` vs. Third-Party OAuth) — **UNVERIFIED UNTIL TESTED**
- CreatorMitra's documented auth architecture (`AD-011`, [`INSTAGRAM_AUTH_ARCHITECTURE.md`](./INSTAGRAM_AUTH_ARCHITECTURE.md)) authenticates **multiple independent external creators** via `"Continue with Instagram"` (`authorization_code` -> per-user encrypted token in `oauth_tokens` -> `social_accounts` `(platform='instagram', ig_user_id)`).
- A **System User Access Token (SUAT)** in Meta Business Portfolio normally authenticates assets/accounts assigned to that Business System User rather than arbitrary external SaaS creators signing up through a public browser OAuth prompt.
- **Status:** **Multi-user SaaS compatibility is UNVERIFIED until tested.** Stage 4.3 must confirm whether the configured **Unified Login** OAuth app issues per-user authorization codes & user access tokens for arbitrary external Creator accounts, OR whether SUAT is restricted to owner/managed test assets while interactive users require standard per-user OAuth tokens (`instagram_business_basic` / `instagram_basic` user token exchange).

### 2.2 Insights Permission Status (`instagram_manage_insights` Configured, Unapproved & Unverified)
- All `4` permissions (`instagram_basic`, `instagram_manage_messages`, `instagram_manage_comments`, `instagram_manage_insights`) are now configured in Meta Unified Login.
- However, **`instagram_manage_insights` is NOT yet App Review approved (`Advanced Access`) and has NOT yet been verified through an actual Meta Graph API request**. Per strict provenance governance (`PD-007`, `AD-008`), live Insights ingestion (`views`, `reach`, `saves`, `shares`, `Module 6` Audience Insights) remains gated until Tester API verification and Meta App Review pass.

### 2.3 Endpoint Host & Scope Taxonomy Reconciliation
- [`PHASE_4_3_0_OAUTH_READINESS_AUDIT.md`](../04-engineering/PHASE_4_3_0_OAUTH_READINESS_AUDIT.md) and [`INSTAGRAM_AUTH_ARCHITECTURE.md`](./INSTAGRAM_AUTH_ARCHITECTURE.md) originally documented `www.instagram.com/oauth/authorize`, `api.instagram.com/oauth/access_token`, and `graph.instagram.com/v27.0/me` using `instagram_business_basic` and `instagram_business_manage_insights` *(superseded for Unified Login by [`UNIFIED_LOGIN_ARCHITECTURE.md`](./UNIFIED_LOGIN_ARCHITECTURE.md))*.
- Because **Unified Login** is configured with **`instagram_basic`**, **`instagram_manage_messages`**, **`instagram_manage_comments`**, and **`instagram_manage_insights`**, the exact `config_id` dialog URL, `graph.facebook.com/v27.0` asset discovery (`client_business_id` -> `owned_instagram_accounts`), and `signed_request` `user_id` format (`UD-12`) must be verified against the active Meta App Dashboard setup before Stage `4.3.4`/`4.3.5` implementation.

### 2.4 Mapping to CreatorMitra Product Modules

| Configured Permission | Existing CreatorMitra Modules Supported | Additional Proposed Extension | Verification / Blocker Status |
| :--- | :--- | :--- | :--- |
| **`instagram_basic`** | Partial `Module 2` login/profile/basic media metadata (`Modules 3, 4`) *(pending user-OAuth vs SUAT check)* | — | Must verify multi-user OAuth token flow + App Review. |
| **`instagram_manage_insights`** | **`Module 2` Insights Sync, `Module 5` Reach/Views/Saves/Shares & `Module 6` Audience Insights** | — | **Configured; NOT yet App Review approved or verified through an actual API request** (`Phase 7` gated). |
| **`instagram_manage_messages`** | *Not used by Core `Modules 1–12` MVP* | **Proposed Module 13** *(Comment-to-DM Automation)* | Requires Webhook verification + App Review (`Advanced Access`). |
| **`instagram_manage_comments`** | *Not used by Core `Modules 1–12` MVP* *(except future `reply_to_comment`)* | **Proposed Module 13** *(Comment-to-DM Automation)* | Requires Webhook verification + App Review (`Advanced Access`). |

---

## 3. Pending Meta Dashboard & Compliance Work

All `5` items below remain **PENDING** (not yet configured or verified):

| # | Pending Meta Work Item | Why Required | Target Gate |
| :---: | :--- | :--- | :--- |
| 1 | **Redirect URL (`META_REDIRECT_URI`)** | Exact HTTPS callback URL registered in Meta App Dashboard so OAuth code exchange matches byte-for-byte. | Pre-`4.3.5` / `4.3.10` Dev Mode Test |
| 2 | **Login URL / OAuth Authorize Setup** | Confirm exact configured OAuth Login URL & parameters for Unified Login in the Meta App Dashboard. | Pre-`4.3.5` / `4.3.10` Dev Mode Test |
| 3 | **Tester Account Configuration** | Add `Own Test Account` (and dev tester Professional Creator/Business accounts) under App Roles & accept Tester invites inside Instagram Settings. | Stage `4.3.10` Dev Mode Test |
| 4 | **Webhook Callback & Verification** | Configure public HTTPS endpoint (`GET` `hub.verify_token`/`hub.challenge` verification + `POST` `X-Hub-Signature-256` / `signed_request` handling for deauthorize, data deletion, comments/messaging). | Stage `4.3.8` (Compliance) & `Module 13` (Messaging/Comments) |
| 5 | **Meta App Review (`Advanced Access`)** | Submit screencasts, test instructions, Business Verification (if requested), and legal URLs (Privacy Policy, Terms, Data Deletion URL) before allowing external non-tester users. | Public Onboarding & `Phase 7` / `Module 13` |

---

## 4. Recommended Verification Steps Before Modifying Code

1. **Confirm Redirect URL, Login URL, and Tester Account** in Meta Developer Dashboard (keep secrets out of Git and chat).
2. **Empirically test OAuth Authorization Code Exchange (`config_id`) vs. SUAT & `instagram_manage_insights` API Request:** With a Tester Professional account over HTTPS (`mkcert`/`ngrok`), prove whether **multi-user SaaS per-creator tokens** work under Unified Login and verify `instagram_manage_insights` responses via an actual API request before enabling live Insights sync.
3. Record verified findings back into [`INSTAGRAM_AUTH_ARCHITECTURE.md`](./INSTAGRAM_AUTH_ARCHITECTURE.md) and [`PHASE_4_3_0_OAUTH_READINESS_AUDIT.md`](../04-engineering/PHASE_4_3_0_OAUTH_READINESS_AUDIT.md) *only after* owner-approved verification, then proceed with Stage `4.3.1+`.
