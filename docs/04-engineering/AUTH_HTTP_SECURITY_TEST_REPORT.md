# CreatorMitra — Authentication HTTP Security Test Report (Milestone 2B.2)

- **Scope:** HTTP API Security, Cookie Isolation, CSRF & Origin Validation, Google OIDC/PKCE, Email Delivery Fail-Closed Controls, Rate Limiting, and PostgreSQL RLS Tenant Isolation
- **Primary HTTP Test Suite:** [test_auth_http_api.py](../../backend/tests/test_auth_http_api.py)
- **Full Suite Execution Result:** `55 passed, 0 failed, 0 skipped` (`48.56s` pytest runtime in isolated ephemeral PG `18.4`)
- **Local Alembic Head:** `0004_restore_platform_auth (head)` (Live Supabase untouched)

---

## 1. HTTP Security Test Matrix

| Security Area | Endpoint(s) Tested | Verified Assertions | Result |
| :--- | :--- | :--- | :--- |
| **Origin Allowlist** | `/signup`, `/login`, `/refresh`, etc. | Missing `Origin`/`Referer` and disallowed `Origin: https://evil.example.com` rejected with `403 CSRF_ORIGIN_MISMATCH`. | PASS |
| **Double-Submit CSRF** | `/refresh`, `/logout`, `/logout-all`, `/link/google` | Missing or mismatched `X-CSRF-Token` against `cm_csrf_token` rejected with `403 CSRF_TOKEN_INVALID`. | PASS |
| **Cookie Attributes & Token Non-Exposure** | `/login`, `/refresh`, `/google/callback` | `cm_access_token` (`HttpOnly`, `Path=/`, `SameSite=lax`), `cm_refresh_token` (`HttpOnly`, `Path=/api/v1/auth`, `SameSite=lax`), `cm_csrf_token` (`HttpOnly=False`, `Path=/`); `Secure` flag verified with `cookie_secure=True` over `https://testserver`; JSON bodies expose zero access/refresh tokens. | PASS |
| **Refresh Rotation & Family Revocation Persistence** | `/refresh` | Rotating refresh cookie invalidates old token; replaying old token returns `401 SESSION_REUSE_DETECTED` AND commits PostgreSQL family revocation so subsequent use of the newer token also fails `401 SESSION_REUSE_DETECTED`. | PASS |
| **Session & Instagram Isolation on Logout** | `/logout`, `/logout-all`, `/me` | `/logout` and `/logout-all` revoke active `user_sessions` (`204 No Content`), clear cookies, and preserve active `social_accounts` & `oauth_tokens`. `/me` returns separated `instagram_connection` metadata without `oauth_tokens` and enforces `creatormitra_app` RLS across users (`User B` sees `None`). | PASS |
| **Fail-Closed Email & Honest Delivery** | `/signup`, `/resend-verification`, `/forgot-password` | Unconfigured or `in_memory` in `production` fails closed with `503 EMAIL_DELIVERY_UNAVAILABLE` identically for missing/existing emails; `InMemoryEmailSender` in `test` reports `email_delivered_externally: false`, `delivery_status: "in_memory_captured"`. | PASS |
| **Anti-Enumeration & Email Verification Gate** | `/login`, `/verify-email`, `/resend-verification`, `/forgot-password`, `/reset-password` | Wrong password on unverified user -> `401 INVALID_CREDENTIALS`; valid password on unverified user -> `403 EMAIL_VERIFICATION_REQUIRED`; resend & forgot-password produce byte-identical payloads for existing and nonexistent emails; replay of verification/reset tokens rejected (`400`); password reset revokes active sessions. | PASS |
| **Google OIDC PKCE, Open Redirect & SEC-02 Collisions** | `/google/start`, `/google/callback` | `//evil.com` `next` param sanitized to `/dashboard`; `code_challenge_method=S256` & `nonce` enforced; tampered or replayed `cm_google_oauth_state` rejected (`401 OAUTH_STATE_INVALID`); unverified collision redirects to `/login?error=email_verification_required` with no cookies; verified collision redirects to `/login?error=link_required` with no merge/cookies. | PASS |
| **Explicit Account Linking Re-Auth** | `/link/google` | Enforces CSRF + authenticated session; rejects invalid `current_password` (`401`) and succeeds when password + verified Google ID token email match, enabling subsequent Google sign-in. | PASS |
| **Role Escalation Denial** | `/signup` | `SignupRequest` rejects client-supplied `"role": "admin"` (`422`) and DB helper hardcodes `'creator'`. | PASS |
| **Rate Limiting** | `/login` | Exceeding sliding-window threshold returns `429 RATE_LIMITED` with `details.retry_after_seconds >= 1`. | PASS |
| **OpenAPI Schema Completeness** | `/openapi.json` | All 13 `/api/v1/auth/*` routes verified present. | PASS |

---

## 2. Static & Full Regression Verification

| Suite / Tool | Command Scope | Outcome |
| :--- | :--- | :--- |
| **Ruff** | `backend\app`, `backend\tests`, `backend\scripts`, `backend\migrations` | PASS (`All checks passed!`) |
| **Mypy** | `app`, `tests`, `scripts` (`60` files) | PASS (`Success: no issues found in 60 source files`) |
| **Full Pytest (Isolated PG `18.4`)** | All `11` test files (`55` tests including HTTP auth, unit auth, config, migrations, RLS, `TokenVaultService`, ingestion API/pipeline, health, exceptions/logging, isolation) | PASS (`55 passed, 0 failed, 0 skipped` in `48.56s`) |
