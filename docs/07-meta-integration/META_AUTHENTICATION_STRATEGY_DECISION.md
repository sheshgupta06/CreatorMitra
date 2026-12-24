# CreatorMitra — Meta Authentication Strategy Decision

**Document ID:** `CM-META-012`  
**Date:** `2026-12-13`  
**Decision Reference:** [`DECISIONS.md`](../03-architecture/DECISIONS.md) (`AD-016`)  
**Primary Sources:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf), [`META_SUAT_FINAL_COMPATIBILITY_AUDIT.md`](./META_SUAT_FINAL_COMPATIBILITY_AUDIT.md), [`UNIFIED_LOGIN_ARCHITECTURE.md`](./UNIFIED_LOGIN_ARCHITECTURE.md), [`META_INSTAGRAM_LOGIN_IMPLEMENTATION_PLAN.md`](./META_INSTAGRAM_LOGIN_IMPLEMENTATION_PLAN.md), [`OVERALL_PROJECT_STATUS.md`](../00-project-management/OVERALL_PROJECT_STATUS.md)

---

## 1. Strategic Architecture Decision

CreatorMitra preserves all **12 original product modules** (`AI-Powered Creator Intelligence & Growth Platform`) and **12 development phases** (`Proposed Module 13 — Comment-to-DM Automation` remains strictly outside the original MVP scope).

To deliver seamless multi-user onboarding for independent Instagram creators while preserving future extensibility for business teams and agencies, CreatorMitra adopts a **Two-Tier Provider Strategy behind a Common Meta Integration Abstraction (`MetaOAuthProvider`)**:

1. **PRIMARY Onboarding Integration — Instagram API with Instagram Login (*Business Login for Instagram*):**
   - Target users: Independent **Instagram Professional (`Creator` and `Business`)** accounts connecting via `"Continue with Instagram"`.
   - Official hosts & tokens: `www.instagram.com/oauth/authorize` -> `api.instagram.com/oauth/access_token` -> `graph.instagram.com` (`v27.0`), issuing **60-day refreshable Instagram User Access Tokens** (`instagram_business_basic`, `instagram_business_manage_insights`).
   - Database fit: **100% compatible with existing `0003` schema** (`social_accounts`, `oauth_tokens`, `resolve_or_provision_instagram_user`, `handle_meta_deauthorize`).
2. **OPTIONAL SECONDARY Integration — Facebook Login for Business / Unified Login (`SUAT`):**
   - Target users: Future **business clients and agency portfolios** managing shared brand assets (`client_business_id`, `config_id`, Business Integration `SUAT` with `Expiration: Never`).
   - Current status: **Optional / Secondary** (`not` primary creator login). Activated only after validating `T3`/`T4` multi-account UX, `business_management` discovery behavior, and adding additive `0004`/`0005` portfolio tracking columns (`client_business_id`, `meta_app_scoped_user_id`, `handle_business_integration_uninstall`).
3. **Non-Interchangeability Rule:** Both protocols have incompatible OAuth dialogs, token exchange endpoints, Graph hosts (`graph.instagram.com` vs `graph.facebook.com`), permission taxonomies, refresh semantics, and asset discovery flows. They **must never be mixed implicitly** and are isolated behind `MetaOAuthProvider`.

---

## 2. Side-by-Side Comparison (`Instagram Login` vs. `Unified Login SUAT`)

| Dimension | Primary: *Instagram API with Instagram Login* | Optional Secondary: *Unified Login (`config_id` + `SUAT`)* |
| :--- | :--- | :--- |
| **Target Persona** | **Independent Instagram Creators & solo Business accounts** (`BP-S3` primary persona) | **Agencies, multi-brand teams & Business Portfolios** |
| **Meta Business Portfolio Required?** | **No** *(zero Business Portfolio friction)* | **Yes** *(mandatory Business Portfolio context)* |
| **Facebook Page Required?** | **No** | **No** |
| **Credentials Used** | `INSTAGRAM_APP_ID` / `INSTAGRAM_APP_SECRET` (`www.instagram.com`, `api.instagram.com`, `graph.instagram.com`) | `META_APP_ID` / `META_APP_SECRET` / `META_LOGIN_CONFIG_ID` (`www.facebook.com/dialog/oauth`, `graph.facebook.com`) |
| **Token Model & Lifecycle** | 1h short-lived -> ~60d long-lived **Instagram User Access Token** (`refresh_access_token` >= 24h old) | Non-expiring (`Never`) **Business Integration System User Access Token** bound to `client_business_id` |
| **Discovery Endpoint** | `GET https://graph.instagram.com/v27.0/me?fields=id,user_id,username,account_type` | `GET /v27.0/me?fields=client_business_id` -> `/{client_business_id}/owned_instagram_accounts` *(requires `business_management` check!)* |
| **Core Creator Analytics Scopes** | `instagram_business_basic`, `instagram_business_manage_insights` *(documented & direct)* | `instagram_basic`, `instagram_manage_insights` *(configured, unapproved/unverified via API; missing `business_management`)* |
| **Current `0003` DB Readiness** | **Ready for `Stages 4.3.1`–`4.3.7`** *(only `0004` `handle_meta_data_deletion` needed for `4.3.8`)* | **Requires schema additions** (`client_business_id`, `meta_app_scoped_user_id`, `handle_business_integration_uninstall`) |
| **Dashboard Tab Risk Note** | Must verify *API setup with Instagram login* is active & enabled in the Meta App Dashboard for the project's App ID. | `config_id` is already generated in the Meta Dashboard (without `business_management` yet). |

---

## 3. Common Meta Provider Abstraction Design

To prevent provider lock-in and duplicated business logic across OAuth, Vault, and Phase 7 Sync:

```text
  OAuthService (/start, /callback) ──┐
  InstagramLifecycleService (/sync) ──┼──► MetaOAuthProvider (Protocol)
  WebhookService (/deauth, /delete) ──┘         ├── InstagramLoginProvider (PRIMARY - Phase 4.3)
                                                └── UnifiedLoginProvider   (OPTIONAL SECONDARY - Deferred/Gated)
```

- **Shared Downstream Contracts:**
  - Every provider adapter normalizes responses into `MetaAuthenticatedAccount(provider_key, ig_user_id, username, account_type, granted_scopes, access_token, expires_at, metadata_json)`.
  - `TokenVaultService` (`MultiFernet`), `SessionService`, `creatormitra_app` RLS policies, and analytics normalization pipelines consume the unified domain output without knowing whether upstream calls targeted `graph.instagram.com` or `graph.facebook.com`.
  - Refresh workers inspect `oauth_tokens.expires_at` (refreshing expiring Instagram User tokens via `InstagramLoginProvider.refresh_long_lived_token()` and skipping refresh on non-expiring `BISU` tokens).

---

## 4. Consequences & Required Next Actions Before Stage `4.3.1`

1. **Meta Dashboard Verification (`Blocking Pre-4.3.1 Check`):** Verify in the Meta Developer Dashboard that **Instagram API with Instagram Login** (*API setup with Instagram login*) can be enabled/configured to obtain the **`Instagram App ID`**, **`Instagram App Secret`**, HTTPS Redirect URI, and Creator Tester account (`Own Test Account`). *(Wait for owner confirmation on whether the current Meta App shows the Instagram Login setup tab or requires creating/configuring an Instagram Login configuration alongside Unified Login.)*
2. **Code Architecture Readiness:** All Phase `4.3.1`–`4.3.10` implementations follow [`META_INSTAGRAM_LOGIN_IMPLEMENTATION_PLAN.md`](./META_INSTAGRAM_LOGIN_IMPLEMENTATION_PLAN.md) using the `MetaOAuthProvider` abstraction so adding the optional secondary `UnifiedLoginProvider` later requires **zero** auth/session refactoring.
3. **Zero Regression on Existing Foundations:** `0003_instagram_auth_foundation`, `creatormitra_app` (`NOBYPASSRLS`), `require_role()`, and `26/26` existing tests remain untouched and valid.
