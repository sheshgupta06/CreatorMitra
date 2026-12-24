# CreatorMitra — Multi-User Unified Login OAuth Verification & Test Plan

**Document ID:** `CM-META-008`  
**Phase:** Phase 4.3.0.2 — Unified Login Architecture Reconciliation *(Test Plan Only — No Tokens Generated, No Code Modified)*  
**Primary References:** [`UNIFIED_LOGIN_ARCHITECTURE.md`](./UNIFIED_LOGIN_ARCHITECTURE.md), [`META_PERMISSION_MATRIX.md`](./META_PERMISSION_MATRIX.md), [`META_UNIFIED_LOGIN_COMPATIBILITY_REPORT.md`](./META_UNIFIED_LOGIN_COMPATIBILITY_REPORT.md), [`INSTAGRAM_AUTH_IMPLEMENTATION_CHECKLIST.md`](./INSTAGRAM_AUTH_IMPLEMENTATION_CHECKLIST.md), [`SECURITY.md`](../04-engineering/SECURITY.md)

---

## 1. Purpose & Empirical Verification Principle

This test plan verifies whether the configured **Meta Instagram API with Unified Login** (`config_id` + Business Integration System User Access Token) genuinely works across independent multi-user CreatorMitra tenants before production onboarding.

**Strict Rules:**
- Automated CI/local pytest suites (`creatormitra_test`, `creatormitra_app`) use **`httpx.MockTransport`** with real PostgreSQL RLS + real Redis (`GETDEL`) and zero external Meta calls.
- Live **Development Mode** manual tests run strictly with authorized **Meta App Tester** accounts over HTTPS (`mkcert` / `ngrok`), never storing secrets/tokens in Git or logs, and **never claiming undocumented behavior as verified until observed**.

---

## 2. Development Mode Test Accounts Matrix

Before executing live Meta tests (post-Stage `4.3.5` / `4.3.10`), register and confirm invite acceptance for **4 distinct Tester personas**:

| Tester Account ID | Account Profile Type | Purpose in Test Plan |
| :---: | :--- | :--- |
| **`T1` — Owner Professional Account** | Instagram Creator or Business (`ADMIN_IG_USER_IDS` match) | Verifies single Super Admin (`role = 'admin'`) provisioning (`AD-015`). |
| **`T2` — External Business / Creator with Portfolio** | Separate IG Professional account owned by a different user & Business Portfolio (`!= T1`) | Verifies independent multi-user `BISU` token (`client_business_id` A vs B), normal `role = 'user'`, and zero cross-tenant bleed. |
| **`T3` — Solo Instagram Creator *(No Prior Business Portfolio)*** | Standalone IG Creator account without an existing Meta Business Portfolio | **CRITICAL UX GATE:** Empirically tests whether solo IG Creators can complete Unified Login (`dialog/oauth` `config_id`) smoothly, or whether Business Portfolio creation/FB login causes drop-off or `{"data": []}`. |
| **`T4` — Multi-Account Business Portfolio** | Business Portfolio owning **`>= 2`** Instagram Professional accounts (`owned_instagram_accounts`) | Tests multi-account selection, `{"data": []}` partial/zero selection error handling, and `1:N` `social_accounts` boundaries. |
| **`T5` — Personal Instagram Account** *(negative test)* | Personal (non-Professional) IG account added/tested | Verifies clean rejection (`/login?error=professional_account_required`) with `0` persisted DB rows. |

---

## 3. Verification & Automated + Manual Test Scenarios

### Suite A — Pre-Implementation Meta Dashboard Gate (`Manual / Unverified Until Run`)

| Case ID | Scenario | Expected Verification Criterion | Blocking If Failed? |
| :---: | :--- | :--- | :---: |
| **TC-UL-01** | **Verify OAuth `config_id` Token Model vs Static SUAT** | Initiating `GET https://www.facebook.com/dialog/oauth?client_id=...&config_id=...&redirect_uri=...&response_type=code&state=...` as `T1` and exchanging `?code=` at `GET https://graph.facebook.com/v27.0/oauth/access_token` returns a valid access token whose `/debug_token` shows `is_valid = true`, `type = "SYSTEM_USER"`, and distinct `client_business_id`. | **YES** *(Static-only SUAT = `NO-GO`)* |
| **TC-UL-02** | **Verify `client_business_id` & Asset Discovery** | Calling `GET /v27.0/me?fields=client_business_id` returns `{ id, client_business_id }`; `GET /v27.0/{client_business_id}/owned_instagram_accounts` (or `client_instagram_accounts`) returns `T1`'s IG account `id` & `username`. | **YES** |
| **TC-UL-03** | **Verify `UD-12` ID Parity Across Login & Webhooks** | Trigger Deauthorize / Data Deletion test in Meta Dashboard for `T2` and inspect decoded `signed_request.user_id` **and** `business_integration_uninstall` payload (`business_manager_id`) to confirm whether `signed_request` emits Facebook App-Scoped ID (`me.id`), `ig_user_id`, or both. | **YES** *(Required before `0004` / `4.3.8`)* |

### Suite B — Multi-User SaaS Isolation & Solo/Multi-Account Tester Flows

| Case ID | Scenario | Setup & Steps | Pass Criteria |
| :---: | :--- | :--- | :--- |
| **TC-MU-01** | **Independent Multi-Creator Signup (`T1` vs `T2`)** | `T1` and `T2` complete `"Continue with Instagram"` independently in separate browser profiles. | `T1` gets `role='admin'` (owner match); `T2` gets `role='user'` (`AD-015`). Two distinct `users`, `social_accounts`, `oauth_tokens`, and `user_sessions` rows created. Under `creatormitra_app` (`NOBYPASSRLS`), `T2` sees `0` of `T1`'s rows and `T1`'s `BISU` cannot read `T2`'s IG account. |
| **TC-MU-02** | **Returning Login Idempotency** | `T2` logs out and logs back in via `"Continue with Instagram"`. | Resolves **existing** `users.id` (no duplicate user row), never elevates role to `'admin'`, rotates/updates `oauth_tokens` ciphertext, and issues fresh `UserSession`. |
| **TC-MU-03** | **Solo Creator Without Business Portfolio (`T3`)** | `T3` clicks `"Continue with Instagram"`. Observe exact Meta consent screens, portfolio prompt/creation behavior, and returned `client_business_id` + `owned_instagram_accounts`. | Record actual UX friction/screens empirically. Either `T3` completes cleanly with valid IG account ID OR exact friction/failure blocker is documented before public rollout. |
| **TC-MU-04** | **Zero Asset Selection (`{"data": []}`)** | Tester completes consent dialog after unchecking all IG assets/portfolios (`owned_instagram_accounts` & `client_instagram_accounts` return `[]`). | Backend catches empty asset list, creates **zero** `users`/`oauth_tokens` rows, clears `cm_oauth_state`, and redirects cleanly to `/login?error=no_instagram_account_selected`. |
| **TC-MU-05** | **Multiple Instagram Accounts in One Portfolio (`T4`)** | `T4` selects `>= 2` IG Professional accounts inside one `client_business_id`. | App deterministically selects/prompts primary account (`social_accounts` enforces `UNIQUE(platform, ig_user_id)`) without crashing or leaking assets across tenants. |
| **TC-MU-06** | **Token Encryption & Zero Leakage** | Inspect DB `oauth_tokens.encrypted_access_token`, HTTP headers/cookies, `/api/v1/me`, `/api/v1/instagram/status`, and structured backend logs after login. | DB contains valid `MultiFernet` ciphertext (`!=` plaintext) tagged with `encryption_key_version`; zero plaintext Meta tokens or `client_secret` appear in cookies, API JSON, or logs. |

### Suite C — Security, Revocation, Insights & Comment-to-DM Gates

| Case ID | Scenario | Setup & Steps | Pass Criteria |
| :---: | :--- | :--- | :--- |
| **TC-SEC-01** | **Login CSRF, Replay & Open Redirect Rejection** | Mocked/live `/callback` called with: (a) missing `cm_oauth_state` cookie, (b) replayed `state` after `GETDEL`, (c) `?error=access_denied`, (d) `next=//evil.com`. | (a)/(b) fail cleanly (`/login?error=oauth_state_invalid`); (c) `/login?error=instagram_cancelled`; (d) sanitized to `/dashboard`; `cm_oauth_state` always cleared. |
| **TC-SEC-02** | **Session Lifecycle, CSRF & Token-Family Reuse** | Exercise `/auth/refresh` (with & without `X-CSRF-Token`), replay old `cm_refresh_token`, `/auth/logout`, `/auth/logout-all`, and `POST /instagram/disconnect`. | Missing CSRF -> `403`; replay -> `401 SESSION_REUSE_DETECTED` + entire `token_family_id` revoked; disconnect revokes `oauth_tokens` + all `user_sessions`. |
| **TC-SEC-03** | **Upstream App Uninstall / Deauthorize / Deletion** | Trigger Meta uninstall (`business_integration_uninstall`), `/deauthorize`, and `/data-deletion` with valid & tampered signatures. | Tampered signature -> `400`/`403`; valid signature revokes `social_accounts`/`oauth_tokens`/`user_sessions` idempotently; `/data-deletion` purges PII and serves non-PII status at `GET /data-deletion/{code}`. |
| **TC-INS-01** | **Missing Insights Scope Graceful Degradation** | Authenticated `T2` with only `instagram_basic` (`instagram_manage_insights` omitted/declined) requests future Insights/Analytics views. | Login & basic endpoints succeed; Insights metrics return `null` with `availability_status = 'permission_missing'` (never fabricated `0`s). |
| **TC-DM-01** | **Proposed `Module 13` Webhook Challenge & `X-Hub-Signature-256`** *(Future Module 13 Only)* | Send `GET` `hub.challenge` verification and `POST` `comments`/`messages` payloads with valid & invalid `X-Hub-Signature-256`, plus duplicate `comment_id` delivery and `>7d` stale comment check. | Invalid signature rejected (`403`); duplicate `comment_id` deduplicated (max `1` Private Reply within `7` days; no follow-up outside user-triggered `24h` window). |

---

## 4. Exit Criteria Before External Public Onboarding (`NO-GO` Until All Met)

1. `TC-UL-01` through `TC-UL-03` verified live in Development Mode with real Tester accounts (`T1`–`T4`), confirming multi-user OAuth `config_id` BISU flow works cleanly for both Business Portfolios and solo IG Creators.
2. `instagram_manage_insights` added to `config_id` and verified for `Modules 2, 5, 6` (`Phase 7`).
3. Full backend (`pytest` + `creatormitra_app` RLS + `ruff` + `mypy`) and frontend (`lint` + `typecheck` + `vitest` + `build`) suites pass.
4. Meta **App Review (`Advanced Access`)** approved for all enabled scopes + Business Verification (if requested) + live HTTPS legal URLs (`Privacy Policy`, `Terms`, `Data Deletion Status Page`).
