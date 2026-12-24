# CreatorMitra — Phase 4.3.1 Sequence Reconciliation Report (`CM-ENG-020`)

**Document ID:** CM-ENG-020  
**Status:** Authoritative Sequence Reconciled (Awaiting Owner Approval for Stage 4.3.2)  
**Scope:** Documentation-Only Sequence & Dependency Reconciliation (No Code, DB, `.env`, or Meta Dashboard Changes)  
**Related Documents:**
- [META_INSTAGRAM_LOGIN_IMPLEMENTATION_PLAN.md](../07-meta-integration/META_INSTAGRAM_LOGIN_IMPLEMENTATION_PLAN.md) (`CM-META-011`)
- [META_AUTHENTICATION_STRATEGY_DECISION.md](../07-meta-integration/META_AUTHENTICATION_STRATEGY_DECISION.md)
- [DECISIONS.md](../03-architecture/DECISIONS.md) (`AD-011`, `AD-013`, `AD-014`, `AD-015`, `AD-016`)
- [PHASE_4_3_1_IMPLEMENTATION_REPORT.md](PHASE_4_3_1_IMPLEMENTATION_REPORT.md) (`CM-ENG-019`)
- [SECURITY.md](SECURITY.md)
- [INSTAGRAM_AUTH_ARCHITECTURE.md](../07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md)
- [PHASE_4_3_0_OAUTH_READINESS_AUDIT.md](PHASE_4_3_0_OAUTH_READINESS_AUDIT.md) (`CM-ENG-017`)
- [OVERALL_IMPLEMENTATION_ROADMAP.md](../00-project-management/OVERALL_IMPLEMENTATION_ROADMAP.md) (`CM-PM-005`)

---

## 1. Executive Summary

A sequence discrepancy was flagged between:
- **Alternative perception:** `4.3.2 = OAuth State & Redis Security` / `4.3.3 = Token Vault`
- **Repository baseline & Stage 4.3.1 report:** `4.3.2 = TokenVaultService & signed_request Verifier` / `4.3.3 = Redis OAuth State & Rate Limiter`

**Reconciliation Findings:**
1. **Authoritative Sequence:** The existing repository sequence across [`PHASE_4_3_0_OAUTH_READINESS_AUDIT.md`](PHASE_4_3_0_OAUTH_READINESS_AUDIT.md), [`OVERALL_IMPLEMENTATION_ROADMAP.md`](../00-project-management/OVERALL_IMPLEMENTATION_ROADMAP.md), [`META_INSTAGRAM_LOGIN_IMPLEMENTATION_PLAN.md`](../07-meta-integration/META_INSTAGRAM_LOGIN_IMPLEMENTATION_PLAN.md), and [`PHASE_4_3_1_IMPLEMENTATION_REPORT.md`](PHASE_4_3_1_IMPLEMENTATION_REPORT.md) places **`TokenVaultService` in Stage `4.3.2`** and **Redis OAuth State & Rate Limiter in Stage `4.3.3`**. Zero repository Markdown documents define `4.3.2` as OAuth State.
2. **Coupling Issue Identified:** Grouping `signed_request` HMAC verification inside Stage `4.3.2` alongside `TokenVaultService` created an unnecessary architectural coupling between **symmetric OAuth token encryption** (`MultiFernet` / `TOKEN_ENCRYPTION_KEY*`) and **Meta webhook payload authentication** (`HMAC-SHA256` / `INSTAGRAM_APP_SECRET` / `DATA_DELETION_HASH_PEPPER`), which is not consumed until Stage `4.3.8`.
3. **Final Recommendation:** Keep **`Stage 4.3.2` = `TokenVaultService` (`MultiFernet`) ONLY**, keep **`Stage 4.3.3` = Redis OAuth State (`GETDEL` + `cm_oauth_state`) & Rate Limiter**, and move **`signed_request` HMAC-SHA256 verification + `DATA_DELETION_HASH_PEPPER` hashing into `Stage 4.3.8` (Meta Compliance Webhooks)** in a dedicated webhook security module decoupled from token encryption.

---

## 2. Authoritative Sequence Verification

| Repository Source | Documented `4.3.2` | Documented `4.3.3` | Documented `4.3.4` |
| :--- | :--- | :--- | :--- |
| [PHASE_4_3_0_OAUTH_READINESS_AUDIT.md](PHASE_4_3_0_OAUTH_READINESS_AUDIT.md) (§8) | `TokenVaultService` & `signed_request` Verifier | Redis OAuth State & Rate Limiter | Meta Client (`MetaInstagramClient`) |
| [OVERALL_IMPLEMENTATION_ROADMAP.md](../00-project-management/OVERALL_IMPLEMENTATION_ROADMAP.md) (§3) | `TokenVaultService` + `signed_request` | Redis `GETDEL` + `next_path` + rate limiter | `MetaInstagramClient` |
| [META_INSTAGRAM_LOGIN_IMPLEMENTATION_PLAN.md](../07-meta-integration/META_INSTAGRAM_LOGIN_IMPLEMENTATION_PLAN.md) (§9, pre-update) | Unchanged (`TokenVaultService` & `signed_request` verifier) | Unchanged (Redis state store & rate limiter) | `MetaOAuthProvider` + `InstagramLoginProvider` |
| [PHASE_4_3_1_IMPLEMENTATION_REPORT.md](PHASE_4_3_1_IMPLEMENTATION_REPORT.md) (§9) | `TokenVaultService` (`MultiFernet`) & `signed_request` Verifier | — | — |

**Conclusion:** The authoritative baseline consistently puts the Token Vault before Redis OAuth State (`4.3.2` -> `4.3.3`), rather than `4.3.2 = OAuth State` -> `4.3.3 = Token Vault`. Furthermore, Stage `4.3.1` already installed `cryptography==46.0.7` and implemented `Settings.token_encryption_key_ring` and `token_encryption_key_version`, making `TokenVaultService` immediately runnable as pure Python unit tests with zero external service dependencies (no Redis or Meta HTTP required).

---

## 3. Dependency & Decoupling Analysis

| Component | Direct Runtime & Config Dependencies | Consumed By | External Infra Needed for Unit Tests? |
| :--- | :--- | :--- | :--- |
| **`TokenVaultService`** | Stage `4.3.1` (`cryptography.fernet.MultiFernet`, `Settings.token_encryption_key_ring`, `token_encryption_key_version`) | Stage `4.3.5` (OAuth callback persistence), Stage `4.3.7` (token refresh & API calls) | **No** (pure cryptography in-memory) |
| **Redis OAuth State, Login-CSRF (`cm_oauth_state`) & Rate Limiter** | Stage `4.3.1` (`Settings.redis_url`, `redis.asyncio`, `GETDEL` atomic single-use store) | Stage `4.3.5` (`/auth/instagram/start`, `/auth/instagram/callback`), Stage `4.3.6` (auth rate limits), Stage `4.3.8` (status polling rate limits) | **Yes** (`redis.asyncio` / Redis container or async fake) |
| **`MetaOAuthProvider` + `InstagramLoginProvider`** | Stage `4.3.1` (`INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET`, `INSTAGRAM_REDIRECT_URI`, `INSTAGRAM_API_VERSION`, `INSTAGRAM_SCOPES`, `httpx`) | Stage `4.3.5`, Stage `4.3.7` | **No** (mocked HTTP transport in unit tests) |
| **`signed_request` HMAC-SHA256 Verifier & Deletion Hasher** | Stage `4.3.1` (`INSTAGRAM_APP_SECRET`, `DATA_DELETION_HASH_PEPPER`, stdlib `hmac` / `hashlib` / `base64`) | **Stage `4.3.8` ONLY** (`/deauthorize`, `/data-deletion`) | **No** (pure stdlib `hmac`/`hashlib`) |

### Strict Decoupling Guarantee (`signed_request` vs `TokenVaultService`)
- `TokenVaultService` performs **reversible symmetric encryption at rest** for Instagram OAuth access tokens stored in `oauth_tokens`, using `TOKEN_ENCRYPTION_KEY`, `TOKEN_ENCRYPTION_PREVIOUS_KEYS`, and `TOKEN_ENCRYPTION_KEY_VERSION` via `MultiFernet`.
- `signed_request` verification performs **asymmetric-payload HMAC-SHA256 signature verification** (`INSTAGRAM_APP_SECRET`, and `META_APP_SECRET` only if optional secondary Unified Login is later enabled) and **one-way salted identity hashing** (`DATA_DELETION_HASH_PEPPER`) for compliance audit records in `data_deletion_requests`.
- Neither module imports, shares keys with, or calls the other. Placing `signed_request` verification in its own webhook security module during **Stage `4.3.8`** guarantees zero key overlap and zero code coupling with `TokenVaultService`.

---

## 4. Clean Dependency-Aware Implementation Sequence (`4.3.2`–`4.3.10`)

| Stage | Scope | Primary Dependencies |
| :--- | :--- | :--- |
| **4.3.1** *(Done)* | Dependencies (`cryptography==46.0.7`), config settings & validation, structured logging redaction | Baseline app |
| **4.3.2** *(Next)* | **`TokenVaultService` (`MultiFernet`) ONLY** — symmetric OAuth token encrypt/decrypt, key-version tracking, rotation test coverage, fail-closed missing/corrupt ciphertext handling | `4.3.1` |
| **4.3.3** | **Redis OAuth State, Login-CSRF & Rate Limiter** — single-use `GETDEL` state store, `cm_oauth_state` cookie binding, open-redirect-safe `next_path`, auth rate limiting | `4.3.1` + Redis |
| **4.3.4** | **`MetaOAuthProvider` & `InstagramLoginProvider`** — `api.instagram.com` authorize/token exchange + `graph.instagram.com` long-lived token/profile/refresh client (`httpx`) | `4.3.1` |
| **4.3.5** | **Instagram OAuth Start & Callback Endpoints** — `/auth/instagram/start`, `/auth/instagram/callback`, user/social_account resolution, `AD-015` `ADMIN_IG_USER_IDS` role assignment, `oauth_tokens` encrypted storage via `TokenVaultService`, CreatorMitra session issuance (`user_sessions` + `cm_access_token`/`cm_refresh_token`/`cm_csrf_token`) | `4.3.2`, `4.3.3`, `4.3.4` |
| **4.3.6** | **Platform Session Lifecycle** — `/refresh`, `/logout`, `/logout-all`, `/me`, refresh rotation & reuse detection | `4.3.3`, `4.3.5` |
| **4.3.7** | **Instagram Connection Management** — `/instagram/status`, `/disconnect`, proactive `refresh_access_token` | `4.3.2`, `4.3.4`, `4.3.5` |
| **4.3.8** | **Meta Compliance Webhooks & `signed_request` Security** — dedicated `signed_request` HMAC-SHA256 verifier, `DATA_DELETION_HASH_PEPPER` deletion hash helper, `/deauthorize`, `/data-deletion`, narrowed migration `0004` (`handle_meta_data_deletion`) | `4.3.1` (+ `4.3.3` if rate-limited) |
| **4.3.9** | **Frontend Auth Proxy & UI** — Next.js `/api/v1/*` edge proxy (`AD-014`) + `"Continue with Instagram"` flow & dashboard connection status | `4.3.5`–`4.3.7` |
| **4.3.10** | **End-to-End Integration, Security Gates & Meta Development Mode Verification** | `4.3.2`–`4.3.9` |

---

## 5. Confirmation of Auth & Session Separation (`AD-011`)

Per [`DECISIONS.md`](../03-architecture/DECISIONS.md) (`AD-011`), [`SECURITY.md`](SECURITY.md), and [`INSTAGRAM_AUTH_ARCHITECTURE.md`](../07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md):
- **CreatorMitra Platform Authentication (`user_sessions` + `cm_access_token` / `cm_refresh_token` / `cm_csrf_token`)** governs access to CreatorMitra's own API and frontend routes.
- **Instagram Account Connection (`social_accounts` + `oauth_tokens`)** stores encrypted Meta/Instagram API tokens (`TokenVaultService`) for Instagram Graph API operations.
- Instagram token expiration, revocation, or `/disconnect` revokes or clears `oauth_tokens` / `social_accounts` connection state without invalidating an active CreatorMitra platform `user_sessions` session; conversely, Meta `/deauthorize` revokes Meta tokens (`social_accounts`/`oauth_tokens`) cleanly according to the documented webhook behavior.

---

## 6. Documentation Updates Applied

- Updated [`META_INSTAGRAM_LOGIN_IMPLEMENTATION_PLAN.md`](../07-meta-integration/META_INSTAGRAM_LOGIN_IMPLEMENTATION_PLAN.md) (§9) to:
  - Scope **Stage `4.3.2`** strictly to **`TokenVaultService` (`MultiFernet`) ONLY**.
  - Explicitly move **`signed_request` HMAC-SHA256 verification and `DATA_DELETION_HASH_PEPPER` deletion hashing into Stage `4.3.8`** inside its own webhook security module, decoupled from `TokenVaultService`.
  - Align Stage `4.3.1` env var names (`TOKEN_ENCRYPTION_KEY`, `TOKEN_ENCRYPTION_PREVIOUS_KEYS`, `TOKEN_ENCRYPTION_KEY_VERSION`, `DATA_DELETION_HASH_PEPPER`) with implemented Stage `4.3.1` settings.
- Preserved [`PHASE_4_3_1_IMPLEMENTATION_REPORT.md`](PHASE_4_3_1_IMPLEMENTATION_REPORT.md) unchanged as the historical Stage `4.3.1` completion record.
- Created this reconciliation report (`CM-ENG-020`). No source code, database schema, Alembic migrations, `.env` files, or Meta Dashboard settings were modified.

---

## 7. Final Recommended Stage 4.3.2 Scope (For Owner Approval)

When authorized by the project owner, **Stage `4.3.2` (`TokenVaultService` Only)** will include:
1. Pure `TokenVaultService` module using `cryptography.fernet.MultiFernet` built from `Settings.token_encryption_key_ring` and stamped with `Settings.token_encryption_key_version`.
2. Safe encrypt/decrypt/rotation-re-encrypt helpers returning ciphertext and key version metadata (`key_version`), failing closed on missing keys or invalid/tampered tokens (`InvalidToken`) without ever logging plaintext tokens or encryption keys.
3. Comprehensive unit tests covering encrypt/decrypt round-trip, multi-key rotation (`TOKEN_ENCRYPTION_KEY` + `TOKEN_ENCRYPTION_PREVIOUS_KEYS`), `MultiFernet.rotate(...)` key-version upgrade, wrong/corrupted token rejection, and missing-key failure behavior.
4. Explicit exclusions from `4.3.2`: **no** `signed_request` verifier (deferred to `4.3.8`), **no** Redis state store (stays in `4.3.3`), **no** Meta HTTP calls (`4.3.4`), **no** OAuth endpoints (`4.3.5`), and **no** database migrations (`0004` stays in `4.3.8`).
