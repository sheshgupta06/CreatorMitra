# CreatorMitra — Phase 2B.2 Platform Authentication HTTP API Report

- **Milestone:** 2B.2 — Platform Authentication HTTP API Implementation
- **Status:** COMPLETED (Local & Isolated PostgreSQL Verified; Live Supabase Untouched)
- **Current Local Alembic Head Revision:** `0004_restore_platform_auth (head)`
- **Live Supabase Execution Gate:** Live Supabase has **not** been modified and awaits explicit owner authorization before running Migration `0004`.

---

## 1. Summary of Architecture & Implemented Modules

All 13 CreatorMitra platform authentication HTTP endpoints are exposed under `/api/v1/auth` via [auth.py](../../backend/app/api/v1/auth.py) and mounted on [router.py](../../backend/app/api/v1/router.py), reusing [PlatformAuthService](../../backend/app/modules/auth/platform_auth_service.py), [SessionService](../../backend/app/modules/auth/session_service.py), [PasswordService](../../backend/app/modules/auth/password_service.py), [GoogleOIDCClient](../../backend/app/modules/auth/google_oauth.py), [VerificationTokenService](../../backend/app/modules/auth/verification_service.py), [AuthRateLimiter](../../backend/app/modules/auth/rate_limiter.py), and [EmailSender](../../backend/app/modules/auth/email_service.py) without duplicating authentication logic.

### Modified & Created Files

| File | Purpose |
| :--- | :--- |
| [auth.py](../../backend/app/api/v1/auth.py) | FastAPI `/api/v1/auth` router exposing all 13 platform auth endpoints, dependency factories (`get_password_service`, `get_email_sender`, `get_auth_rate_limiter`, `get_oauth_state_store`, `get_google_oidc_client`), HttpOnly/Secure/SameSite cookie management, and reuse-persisting `/refresh` transaction handling. |
| [router.py](../../backend/app/api/v1/router.py) | Mounted `auth.router` alongside `health.router` and `ingestion.router`. |
| [oauth_state.py](../../backend/app/modules/auth/oauth_state.py) | Single-use OAuth state + PKCE verifier storage (`RedisOAuthStateStore` via `SET EX 600` + `GETDEL`, `InMemoryOAuthStateStore` for tests) and relative redirect target sanitizer (`sanitize_next_path`). |
| [security.py](../../backend/app/core/security.py) | Extracted `verify_allowed_origin()` helper reused inside `verify_csrf_request()`. |
| [email_service.py](../../backend/app/modules/auth/email_service.py) | Hardened `build_email_sender()` to forbid `in_memory` in `staging`/`production`, added upfront `ensure_available()` fail-closed guard (`503 EMAIL_DELIVERY_UNAVAILABLE`), and explicit `is_external_delivery` / `delivery_status` metadata so in-memory capture is never reported as externally delivered. |
| [platform_auth_service.py](../../backend/app/modules/auth/platform_auth_service.py) | Added upfront `self._email.ensure_available()` checks on email-sending flows (`signup_email`, `resend_verification`, `forgot_password`), `delivery_status` reporting, and RLS-scoped `get_current_user_profile()`. |
| [schemas.py](../../backend/app/modules/auth/schemas.py) | Added sanitized HTTP response DTOs (`SignupResponse`, `LoginResponse`, `RefreshResponse`, `VerifyEmailResponse`, `AntiEnumerationEmailResponse`, `ResetPasswordResponse`, `InstagramConnectionSummary`, `AuthMeResponse`, `GoogleLinkResponse`). |
| [test_auth_http_api.py](../../backend/tests/test_auth_http_api.py) | End-to-end HTTP integration & security test suite covering all 13 endpoints against isolated local PostgreSQL `18.4`. |

---

## 2. Implemented HTTP Endpoints (`/api/v1/auth/*`)

| Method | Path | Protection & Controls | Status Codes |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/signup` | `verify_allowed_origin`, `signup` rate limit, `SignupRequest(extra="forbid")`, `EmailSender.ensure_available()` | `201`, `403`, `409`, `422`, `429`, `503` |
| `POST` | `/api/v1/auth/login` | `verify_allowed_origin`, `login` rate limit, Argon2id-first verification (`SEC-05`), verified-email gate, HttpOnly cookies | `200`, `401`, `403`, `422`, `429` |
| `POST` | `/api/v1/auth/logout` | `verify_csrf_request`, `get_active_principal_and_db` (RLS), revokes session & clears cookies (preserves `oauth_tokens`) | `204`, `401`, `403` |
| `POST` | `/api/v1/auth/logout-all` | `verify_csrf_request`, `get_active_principal_and_db` (RLS), revokes all `user_sessions` (preserves `oauth_tokens`) | `204`, `401`, `403` |
| `POST` | `/api/v1/auth/refresh` | `verify_csrf_request`, `refresh` rate limit, `SessionService.rotate_session_preauth()`, commits reuse revocation before `401` | `200`, `401`, `403`, `429` |
| `GET` | `/api/v1/auth/me` | `get_active_principal_and_db` (RLS), returns user summary + separated `instagram_connection` metadata (zero tokens) | `200`, `401` |
| `POST` | `/api/v1/auth/verify-email` | `verify_allowed_origin`, rate limit, single-use SHA-256 consumption | `200`, `400`, `403`, `429` |
| `POST` | `/api/v1/auth/resend-verification` | `verify_allowed_origin`, rate limit, upfront email availability guard, anti-enumeration constant response | `202`, `403`, `429`, `503` |
| `POST` | `/api/v1/auth/forgot-password` | `verify_allowed_origin`, rate limit, upfront email availability guard, anti-enumeration constant response | `202`, `403`, `429`, `503` |
| `POST` | `/api/v1/auth/reset-password` | `verify_allowed_origin`, `reset_password` rate limit, revokes all `user_sessions`, clears cookies | `200`, `400`, `403`, `429` |
| `GET` | `/api/v1/auth/google/start` | `google_callback` rate limit, S256 PKCE + nonce + `sanitize_next_path`, sets HttpOnly `cm_google_oauth_state`, `GETDEL` Redis state | `302`, `429`, `503` |
| `GET` | `/api/v1/auth/google/callback` | `google_callback` rate limit, constant-time cookie/query state match + single-use `pop_state()`, collision-safe redirect (`SEC-02`) | `302`, `401`, `429`, `503` |
| `POST` | `/api/v1/auth/link/google` | `verify_csrf_request`, `get_active_principal_and_db` (RLS), `google_link` rate limit, `current_password` re-auth + verified Google ID token | `200`, `401`, `403`, `409`, `429` |

---

## 3. Verification Summary & Remaining Blockers

- **Ruff (`ruff check`):** `All checks passed!`
- **Mypy (`mypy app tests scripts`):** `Success: no issues found in 60 source files`
- **Pytest (Isolated Local PostgreSQL `18.4`):** `55 passed, 0 failed, 0 skipped` (`48.56s`)
- **Open Blockers Before Production Traffic:**
  1. **Live Supabase Migration `0004`:** Not yet applied (`0004_restore_platform_auth` tested on isolated PG `18.4` only; awaiting owner approval after pre-migration backup).
  2. **Transactional Email Provider Implementation:** `UnconfiguredEmailSender` intentionally fails closed (`503 EMAIL_DELIVERY_UNAVAILABLE`) for `disabled`, `resend`, `postmark`, `smtp`, and staging/production `in_memory` until a concrete transactional email transport is wired with verified domain credentials.
  3. **Live Google OIDC & Redis Runtime Credentials:** `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, and Redis availability are required at runtime for Google sign-in and sliding-window rate limits / OAuth state storage.
