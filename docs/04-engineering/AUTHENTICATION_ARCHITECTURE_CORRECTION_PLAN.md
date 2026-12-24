# CreatorMitra — Authentication Architecture Correction Plan (`CM-ENG-023`)

**Document ID:** `CM-ENG-023`  
**Updated:** `2026-12-14` *(Security Remediated per Milestone 2A Audit `CM-ENG-027`)*  
**Status:** Reconciled Design Plan *(Pending Explicit Owner Implementation Approval — No Code or Migration Changes Executed)*  
**Trigger:** [`BLUEPRINT_COMPLIANCE_AUDIT.md`](./BLUEPRINT_COMPLIANCE_AUDIT.md) (`CM-ENG-022`) + **Owner Option 1 Decision** restoring [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (`§5A`, `§5B`, `§17`, `§21 Phase 3`, `§24 #3`) as authoritative specification.

---

## 1. Executive Summary & Root Cause Analysis

### 1.1 Root Cause of the Architecture Conflict
1. **Baseline (`0002_core_auth_and_ingestion_foundation`):** Phase `3.1` initially created `public.users` aligned with Blueprint PDF §5A (`email NOT NULL UNIQUE`, `password_hash`, `google_sub UNIQUE`, `is_email_verified`, `CHECK (auth_provider IN ('email', 'google'))`, and `user_roles.role IN ('creator', 'admin')`).
2. **Superseding Mandate (`AD-011` & `AD-015`):** During Phase `3-AUTH`, decision [`AD-011`](../03-architecture/DECISIONS.md) switched CreatorMitra to Instagram-exclusive login (`"Continue with Instagram"` only) and [`AD-015`](../03-architecture/DECISIONS.md) enforced `'user'`/`'admin'` with `uq_user_roles_single_admin`.
3. **Migration `0003_instagram_auth_foundation.py`:** Executed those decisions on Supabase PostgreSQL `17.12` and mirrored them in [`backend/app/models/core.py`](../../backend/app/models/core.py), dropping email/password and Google auth columns and locking `users.auth_provider = 'instagram'`.
4. **Blueprint Compliance Audit (`CM-ENG-022`):** Audited the repository against [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf), surfacing the critical conflict with PDF §5A and §24 #3. The project owner selected **Option 1**: **Blueprint PDF is authoritative; CreatorMitra platform authentication and Instagram OAuth MUST remain separate.**

### 1.2 Live Data & Recovery Risk Assessment (Verified `2026-12-13`)
- **Live Supabase State (Read-Only Probe):** Revision `0003_instagram_auth_foundation`; **all 8 tables currently have `0` rows** (`users: 0`, `user_roles: 0`, `user_sessions: 0`, `data_sources: 0`, `data_import_jobs: 0`, `social_accounts: 0`, `oauth_tokens: 0`, `data_deletion_requests: 0`).
- **Existing Backups:** Pre-`0003` snapshots exist outside Git (`supabase_pre_0003_public.dump` `21,318` B; `supabase_pre_0003_public.sql` `15,746` B).
- **Zero Actual Data Loss / Architectural Guardrail:** Because `users` held `0` rows both before and after `0003`, no real user data was lost. Nevertheless, dropped columns (`password_hash`, `google_sub`, `is_email_verified`) **cannot be recovered from schema alone** in any populated environment; therefore Migration `0004` is designed fail-safely without synthesizing fake emails or credentials.

---

## 2. Exact Target Architecture (Option 1 — Blueprint Compliant)

### 2.1 Strict Layer Separation
1. **CreatorMitra Platform Authentication (`BP-S5A`):**
   - **Identity Methods:** Email + Password Signup/Login (`Argon2id`), Continue with Google (`OIDC + PKCE`), Email Verification, Forgot Password, and Reset Password.
   - **Session Layer:** Existing [`SessionService`](../../backend/app/modules/auth/session_service.py) (`user_sessions` SHA-256 refresh hashes + `token_family_id` reuse detection) + [`core/security.py`](../../backend/app/core/security.py) (`cm_access_token` `15m` JWT + `cm_refresh_token` `14d` opaque + `X-CSRF-Token` double-submit + Origin/Referer validation) + `HttpOnly, SameSite=Lax` cookies over Next.js single-origin edge proxy (`AD-014`).
   - **RBAC:** `creator`, `brand` (UI deferred Phase 11 per `PD-001`), and `admin`, with verified DB principal checks via `require_role(...)`.
2. **Instagram Account Connection (`BP-S5B`, Post-Login Only):**
   - **Precondition:** User MUST already hold an active CreatorMitra session (`principal.user_id`). Instagram OAuth **never** creates platform accounts and **never** serves as CreatorMitra platform login credentials.
   - **Flow:** `CreatorMitra Login -> Dashboard -> POST /api/v1/instagram/connect -> Meta OAuth Authorization -> GET /api/v1/instagram/callback -> Code Exchange -> TokenVaultService (MultiFernet) Encryption -> Authenticated Profile/Media/Insights Sync (Phase 7)`.
   - **Independence:** Expiring, disconnecting (`DELETE /api/v1/instagram/disconnect`), or Meta-deauthorizing (`POST /api/v1/instagram/deauthorize`) Instagram tokens revokes `oauth_tokens` / updates `social_accounts.connection_status` **without logging out or destroying CreatorMitra `user_sessions`**.

### 2.2 Reuse of Completed Phase 4.1–4.3.2 Assets
- **Fully Retained:**
  - `creatormitra_app` (`NOBYPASSRLS`) runtime role & `postgres` migration owner separation (`AD-013`)
  - Stage 3B Supabase Data API lockdown
  - [`TokenVaultService`](../../backend/app/modules/auth/token_vault.py) (`MultiFernet`, Stage `4.3.2` — untouched!)
  - [`SessionService`](../../backend/app/modules/auth/session_service.py) + `rotate_refresh_session_by_hash`
  - [`logging.py`](../../backend/app/core/logging.py) secret scrubbing & [`config.py`](../../backend/app/core/config.py) Instagram/Vault/DB validators
- **Targeted Updates Planned (After Approval):**
  - Corrective Migration `0004` (see [`MIGRATION_0004_DESIGN.md`](./MIGRATION_0004_DESIGN.md)) & [`models/core.py`](../../backend/app/models/core.py)
  - Targeted config updates (`Google OIDC`, `EmailSender`, `FRONTEND_BASE_URL`) keeping `TokenVaultService`, `SessionService`, `INSTAGRAM_*`, and `TOKEN_ENCRYPTION_*` intact, with **zero `ADMIN_EMAILS` env auto-promotion** (`SEC-03` controlled CLI bootstrap only) and synchronized `'creator'` fallback in [`security.py`](../../backend/app/core/security.py#L132-L133) (`SEC-06`).

---

## 3. Backend Architecture Plan

### 3.1 Proposed Dependencies (`backend/requirements.txt` Additions Later When Approved)
- `argon2-cffi` (Argon2id password hashing + transparent rehash on login)
- *(Existing `httpx`, `PyJWT`, `cryptography`, `redis`, `pydantic` already suffice for Google OIDC + PKCE, email HTTP provider APIs like Resend/SES, and Redis rate limiting.)*

### 3.2 Modular Service Boundaries (`backend/app/modules/auth/` & `backend/app/modules/instagram/`)
1. **`app/modules/auth/password_service.py`:** Argon2id hashing/verification with constant-time dummy verification on unknown email to mitigate user enumeration.
2. **`app/modules/auth/google_oauth.py`:** Google OIDC Authorization Code + PKCE (`S256`) URL builder, code exchange via `httpx.AsyncClient`, ID token RS256 signature/issuer/audience/nonce verification (`email_verified=true` mandatory), separate `link_google_account_to_user` authenticated flow (`SEC-02`, zero silent account merges).
3. **`app/modules/auth/email_service.py`:** Provider abstraction (`EmailSender` protocol + Resend/SMTP/in-memory test adapter) for verification & reset emails; raw tokens never logged.
4. **`app/modules/auth/platform_auth_service.py`:** Orchestrates signup (hardcoded `'creator'` via `register_email_user()` — `SEC-01`), login (**`Argon2id` verification BEFORE checking `is_email_verified`/`is_active` — `SEC-05`**), email verification, forgot/reset password, Google login/linking, and `user_verification_tokens` via hardened `SECURITY DEFINER` DB helpers under `creatormitra_app`.
5. **`app/modules/auth/redis_store.py` (Stage `4.3.3`):** Single-use `GETDEL` OAuth state store (supporting `google_login`, authenticated `google_link`, and authenticated `instagram_connect` states) + sliding/fixed-window Redis rate limiter (`429 RATE_LIMITED`).
6. **`app/modules/auth/session_service.py` (Existing):** Refresh rotation & revocation.
7. **`app/modules/auth/token_vault.py` (Existing Stage `4.3.2`):** `MultiFernet` encryption for `oauth_tokens`.
8. **`app/modules/instagram/provider.py` + `connection_service.py`:** `MetaOAuthProvider` + `InstagramLoginProvider` bound strictly to authenticated `owner_user_id` (`social_accounts` + `oauth_tokens` upsert; rejects conflicting IG ownership with `409`).
9. **Routers:** `app/api/v1/auth.py` (`/api/v1/auth/*`) & `app/api/v1/instagram.py` (`/api/v1/instagram/*`), mounted in `api_v1_router` ([`router.py`](../../backend/app/api/v1/router.py)). See [`AUTHENTICATION_API_SPEC.md`](../03-architecture/AUTHENTICATION_API_SPEC.md).

---

## 4. Frontend Architecture Plan (`frontend/`)

### 4.1 Infrastructure Updates (Reusing Existing [`api-client.ts`](../../frontend/src/lib/api-client.ts))
- **Edge Proxy (`AD-014`):** Add `/api/v1/*` rewrite in [`next.config.ts`](../../frontend/next.config.ts) preserving cookies, `Origin`, `Referer`, `X-CSRF-Token`, and `Set-Cookie`.
- **CSRF + Single-Flight Refresh (`api-client.ts`):** Inject `X-CSRF-Token` from `cm_csrf_token` cookie on `POST`/`PUT`/`PATCH`/`DELETE`; add single-flight `POST /api/v1/auth/refresh` retry on `401` for authenticated workspace requests.
- **Reuse Existing UI Primitives ([`components/ui/index.ts`](../../frontend/src/components/ui/index.ts)):** `BrandLogo`, `Button` (`primary` gradient CTA, `secondary`, `outline`), `Card`, `Badge`, `LoadingState`, `ErrorState`, `EmptyState` styled strictly under `DD-001`.

### 4.2 Required Pages & User Flows
| Route | Auth Required | Purpose & Components |
| :--- | :---: | :--- |
| **`/signup`** | Public | Email + password + confirm password form, client/server validation, **"Continue with Google"** (`GET /api/v1/auth/google`), link to `/login`, `"Check your email to verify"` post-signup confirmation state. |
| **`/login`** | Public | Email + password form, **"Continue with Google"**, link to `/forgot-password` and `/signup`, safe query-error banners (e.g., email unverified / OAuth cancelled). **Zero Instagram login buttons.** |
| **`/forgot-password`** | Public | Email submission form calling `POST /api/v1/auth/forgot-password`; always renders generic anti-enumeration confirmation. |
| **`/reset-password`** | Public | Reads `?token=...` query param cleanly; new password form calling `POST /api/v1/auth/reset-password`; redirects to `/login?reset=success`. |
| **`/verify-email`** | Public | Reads `?token=...` and submits `POST /api/v1/auth/verify-email` (`LoadingState` -> verified CTA -> `/login` or `/dashboard`), plus resend verification form. |
| **`/dashboard` & `/settings`** | Authenticated | Protected workspace verifying `GET /api/v1/auth/me`; KPI cards / provenance badges (`user_upload` / `meta_api` / `synthetic_demo`); **"Instagram Connection Status"** card & CTA; authenticated **Link Google Account** flow (with recent password confirmation per `SEC-02`) under Settings. |
| **`/instagram-connect`** | Authenticated | Explains Creator/Business eligibility & scopes (`instagram_business_basic`, `instagram_business_manage_insights`), initiates `POST /api/v1/instagram/connect`, handles Meta callback query status, and embeds **`InstagramConnectionStatus`** panel (`connected` / `expired` / `revoked` / `disconnected`, scopes, expiry, Reconnect, & `DELETE /api/v1/instagram/disconnect`). |

---

## 5. Recommended Sequential Implementation Roadmap (After Owner Approval)

1. **Step A — Schema & Model Correction (`Migration 0004`):** Implement & test remediated [`MIGRATION_0004_DESIGN.md`](./MIGRATION_0004_DESIGN.md) on isolated local `creatormitra_test` (`upgrade`, `downgrade`, `SEC-01`–`SEC-06` & RLS tests), take & isolate-verify a filtered pre-`0004` backup on PG `18.4`, and apply `0004` to Supabase only upon explicit owner approval.
2. **Step B — Dependencies, Config & Role Sync:** Add `argon2-cffi`, update `Settings` (Google OIDC, Email sender, `FRONTEND_BASE_URL`; **no `ADMIN_EMAILS` env auto-promotion**, keep `TokenVaultService` untouched), sync `'creator'` fallback in [`security.py`](../../backend/app/core/security.py#L132-L133), extend `logging.py` checks (`code_verifier`, `nonce`), and add `backend/scripts/bootstrap_super_admin.py` CLI (`DIRECT_DATABASE_URL` / `postgres` only).
3. **Step C — Redis State Store & Rate Limiter (`Stage 4.3.3`):** Single-use `GETDEL` store supporting both Google login and authenticated `owner_user_id`-bound Instagram connect + sliding-window rate limits.
4. **Step D — Platform Auth Services & Endpoints (`Stage 4.3.4A`–`4.3.5A`):** Password hashing, Email verification/reset, Google OIDC + PKCE client, `POST /signup|login|logout|refresh|verify-email|forgot-password|reset-password`, `GET /google|google/callback|me`.
5. **Step E — Meta Instagram Provider & Post-Login Connect Endpoints (`Stage 4.3.4B`–`4.3.8`):** `InstagramLoginProvider`, `POST /instagram/connect`, `GET /instagram/callback`, `GET /instagram/status`, `DELETE /instagram/disconnect`, and Meta webhooks (`/deauthorize`, `/data-deletion` + `signed_request`).
6. **Step F — Frontend Proxy & Auth/Connect Pages (`Stage 4.3.9`) + E2E Verification (`Stage 4.3.10`).**

---

**Stopped awaiting explicit owner approval of this correction plan and Migration `0004` design.**
