# CreatorMitra — Security, Auth & Privacy Architecture

**Document ID:** `CM-ENG-001`  
**Phase:** Phase 2 — Project Foundation  
**Primary References:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Sections 5, 14, 17, 24), [`PRD.md`](../01-product/PRD.md) (`FR-AUTH-*`, `NFR-SEC-01`–`03`), [`DATASET_AUDIT_REPORT.md`](../02-research/DATASET_AUDIT_REPORT.md)  
**Status:** Phase 2 Baseline

---

## 1. Authentication & Authorization Architecture (`FR-AUTH-01`–`06`)

### 1.1 Instagram-Exclusive Auth & Strict Token Layer Separation (`AD-011`)
- **Sole Authentication Mechanism:** CreatorMitra authenticates users **exclusively via Meta's official Instagram Login OAuth ("Continue with Instagram")** supporting Instagram Professional (`Creator` and `Business`) accounts. Email/password auth, password resets, and Google OAuth are permanently disabled; CreatorMitra **never** collects or stores Instagram passwords.
- **Session vs. Meta Token Separation:** Application authentication (`cm_access_token` JWT + `cm_refresh_token` -> PostgreSQL `user_sessions`) and RBAC (`creator`, `admin`) remain completely separate from upstream Meta OAuth access tokens (`oauth_tokens`). Instagram access tokens and `META_APP_SECRET` never leave the backend, are never placed in cookies/JWTs, and are never returned to frontend clients.

### 1.2 OAuth State, Single-Origin Edge Proxy, Cookie & CSRF Strategy (`AD-014`, `AD-009`, `AD-010`)
Under the approved Single-Origin Edge Proxy topology (`AD-014`):
- **Single-Origin Proxy Routing:** Production serves UI and `/api/v1/*` from `https://app.creatormitra.com` (Next.js / edge proxy forwarding `/api/v1/*` to FastAPI with `Cookie`, `Origin`, `Referer`, `X-CSRF-Token`, and `Set-Cookie` preserved). Local development mirrors this via relative `NEXT_PUBLIC_API_BASE_URL=/api/v1` and Next.js proxy rewrites.
- **OAuth Login-CSRF Binding (`state` + `cm_oauth_state`):** `/api/v1/auth/instagram/start` requires live Redis (fails closed `503` if Redis is unavailable), stores `SHA-256(state)` + `SHA-256(state_nonce)` in Redis (10-minute TTL, consumed atomically via single-use `GETDEL` on callback), and binds the browser session with an `HttpOnly`, `SameSite=Lax` cookie `cm_oauth_state`. Callbacks missing or failing nonce/state comparison are rejected to stop login-CSRF and replay attacks.
- **Meta Callback Signature Verification (`signed_request`):** Server-to-server `deauthorize` and `data-deletion` webhooks verify Meta's HMAC-SHA256 `signed_request` signature against `META_APP_SECRET` using constant-time comparison before mutating account state.
- **Primary Web Auth:** Short-lived signed **JWT Access Token** (`HS256` with `>= 32`-byte `JWT_SIGNING_KEY`, `15m`) + rotating opaque **Refresh Token** (`Path=/api/v1/auth`, `14d`) stored in **host-only, `HttpOnly`, `Secure`, `SameSite=Lax`** cookies (no `COOKIE_DOMAIN` attribute required).
- **Session Persistence & Reuse Detection (`user_sessions`):** Refresh tokens are stored exclusively as **SHA-256 hashes** (`refresh_token_hash`). Every refresh rotates to a new token within the same `token_family_id`; presenting a previously rotated/revoked token triggers immediate revocation of the entire `token_family_id` (`reuse_detected`).
- **CSRF Protection (`AD-010`):** All cookie-authenticated state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) fail closed (`403`) unless:
  1. Origin or fallback Referer matches `CORS_ORIGINS` (missing both headers rejects `403`), **and**
  2. Double-submit CSRF token validation (`X-CSRF-Token` header matching non-HttpOnly `cm_csrf_token` cookie via `hmac.compare_digest`) passes.
- **CORS Hardening:** Wildcard origins (`*`), wildcard methods (`*`), and wildcard headers (`*`) are strictly prohibited when `allow_credentials=True`. Only explicit methods (`GET, POST, PUT, PATCH, DELETE, OPTIONS`) and explicit headers (`Authorization, Content-Type, X-CSRF-Token, X-Request-ID`) are allowed.
- **Single Super Admin & RBAC Isolation (`AD-015`, `FR-AUTH-06`, `AC-AUTH-04`–`05`):** Every user-scoped repository method requires an explicit `owner_user_id` parameter resolved from the verified server-side session—never accepted from request payloads or query params. Admin endpoints enforce `require_role("admin")` (`role == "admin"` + active DB check). Exactly one Super Admin (`ADMIN_IG_USER_IDS`, single verified `ig_user_id`, planned PostgreSQL index `uq_user_roles_single_admin`) is permitted; no public admin registration or self-promotion endpoint exists, and Meta App Admin/Developer/Tester accounts not matching the owner ID receive strictly the normal user role (`'user'` confirmed for planned migration `0003`; `0002` retains `'creator'` until `0003` executes).

---

## 2. Token, Secret & API Security (`NFR-SEC-01`–`02`)

1. **OAuth Token Vault:** `oauth_tokens.encrypted_access_token` is encrypted at rest using `MultiFernet([primary, *previous])` initialized from `OAUTH_TOKEN_ENCRYPTION_KEY` + optional `OAUTH_TOKEN_ENCRYPTION_PREVIOUS_KEYS`, persisting `encryption_key_version` metadata on every row—key material is injected solely via environment/secrets manager and never committed to source code (`BP-S20 #5`). Decryption `InvalidToken` errors revoke the broken connection without exposing tokens/ciphertext. Structured logs (`logging.py`) redact `"signed_request"`, OAuth `"code"`, `"access_token"`, `"refresh_token"`, and secret headers.
2. **Secret Hygiene & Startup Validation (`AD-010`, `AD-011`):** `.env` files are gitignored; only `.env.example` with empty/placeholder dev values is committed. Outside `development`/`test` (`APP_ENV` in `staging` or `production`), application startup **must fail closed** if `JWT_SIGNING_KEY` is missing/placeholder/`< 32` chars, if `META_APP_ID` / `META_APP_SECRET` / `META_REDIRECT_URI` (non-HTTPS) / `OAUTH_TOKEN_ENCRYPTION_KEY` are missing or invalid, if `DATABASE_URL` uses default dev credentials (`creatormitra`), if `DATABASE_SSL_MODE != "require"`, if `CORS_ORIGINS` includes non-HTTPS URLs, or if `COOKIE_SECURE=false`.
3. **Edge & API Protection:** HTTPS/TLS enforced end-to-end; WAF + reverse proxy security headers (`HSTS`, `X-Content-Type-Options`, `CSP`); Redis-backed sliding-window rate limiting on `/auth/*`, `/uploads/*`, `/ai/*`, and `/mcp`.
4. **Input & Upload Validation:** Strict Pydantic models; CSV/JSON upload size limits, extension/MIME checks, formula-injection sanitization on CSV exports, and private S3 storage (`Block Public Access` enabled, signed temporary URLs only when needed).
5. **Auditability:** All MCP calls (`mcp_audit_logs`), data import jobs (`data_import_jobs`), and AI executions (`ai_usage_logs`) log user ID, action, timestamp, and sanitized status—explicitly redacting tokens, passwords, and raw PII.

---

## 3. Dataset Security, PII Minimization & Privacy Mandates (`Decision 4`)

Per **Phase 1 Closure Decision 4** and [`DATASET_AUDIT_REPORT.md`](../02-research/DATASET_AUDIT_REPORT.md):
1. **Repository & Access Control:** Raw datasets (`data/raw/**`), external exports (`data/external_api/**`), processed outputs (`data/processed/**`), and unmapped raw text files remain strictly excluded from Git via [`.gitignore`](../../.gitignore). Access to `data/raw/` files containing PII (`influencer_database.xlsx` with 897 emails / 429 phones; `Instagram - Reels.csv` with `top_comments` / `tagged_users`) is restricted to local audited research environments and never deployed to production containers or S3 production buckets.
2. **Prohibited PII Ingestion & Exposure:** CreatorMitra MVP ingestion pipelines (`user_upload` and `meta_api`) must **never** extract, store, or expose third-party commenter emails, phone numbers, commenter profile avatars, or tagged-user details (`BP-S4`, `Decision 4`).
3. **Unverified Dataset Restriction (`Decision 1`):** `data/raw/influencers_txt/influencers.txt` (SHA-256 `8A7BBF463905E446357A3E8484176D0EEB0FBEF25522D730339F8A1A86167555`) and all scraped/unlicensed datasets remain strictly prohibited from production, ML training, and public demonstrations.

---

## 4. Data Minimization, Retention & Deletion Policy (`BP-S17`, `Decision 4`)

- **Minimization:** Collect only fields required for Creator Intelligence (`creator_profiles`, `media`, `media_insights`, permitted `audience_insights`) and AI usage telemetry (`ai_usage_logs`).
- **Retention:**
  - `oauth_tokens`: Retained only while account is connected; revoked/purged immediately on disconnect (`POST /api/v1/instagram/disconnect`) or Meta deauthorization (`POST /api/v1/instagram/deauthorize`), both of which also invalidate all active `user_sessions`.
  - Raw uploaded CSV/JSON files in S3: Retained only for configured processing/audit window (proposed **30 days** post-import, `UD-11`) then lifecycle-deleted while keeping normalized DB rows unless user deletes account.
  - Security/audit logs (`mcp_audit_logs`, `ai_usage_logs`): Retained without raw user content/PII for operational & cost accountability (proposed **90–180 days**, `UD-11`).
- **User-Initiated & Meta-Initiated Deletion (`DELETE /api/v1/me`, `POST /api/v1/instagram/data-deletion`):** Cascading deletion of `oauth_tokens`, `social_accounts`, `creator_profiles`, `media`, `media_insights`, `media_performance_history`, `audience_insights`, `analysis_reports`, `ai_recommendations`, `content_ideas`, `user_sessions`, `users`, and queued S3 object purge within SLA (`UD-11`), returning Meta's `{ url, confirmation_code }` response for signed webhook calls.
- **Pre-Production Legal Gate (`RSK-10`):** Privacy Policy and Terms of Service must be published prior to Meta App Review (Phase 7) and public launch (Phase 12).

- **Third-Party Public Profile Disclosure:** CreatorMitra's public Instagram profile import uses a third-party public-data provider. The Privacy Policy and applicable legal notices must disclose the provider, requested public profile fields, processing purpose, retention/deletion behavior, and that this data is not official Instagram Insights or directly Instagram-authorized account data. Provider identifiers remain internal audit metadata; normal CreatorMitra UI must use neutral product terminology.

---

## 5. Database Security, Runtime Role & RLS Isolation (`AD-013` / Stage 3B)

- **Stage 3B Supabase Lockdown Boundary Preserved (Currently Active):** All `6` existing `public` tables have `ROW LEVEL SECURITY` enabled (`relrowsecurity = true`), zero permissive policies for `PUBLIC`/`anon`/`authenticated`/`service_role`, and Data API disabled. Every new table planned for migration `0003` (`social_accounts`, `oauth_tokens`, `data_deletion_requests` — **not yet created**) and future phases **must** execute `ALTER TABLE public.<table_name> ENABLE ROW LEVEL SECURITY;` inline (`REV-04`). **Application-user RLS isolation is not yet active on the database** because runtime still connects as `postgres` (`rolbypassrls = true`) at `0002`.
- **Planned Migration vs. Runtime Separation (`AD-013` Option B — Approved, Not Yet Executed):**
  1. **`postgres` (`DIRECT_DATABASE_URL`, Migrations & Admin Only):** Retains object ownership and executes Alembic DDL (`CREATE`, `ALTER`, `DROP`, `ENABLE ROW LEVEL SECURITY`). Never used by FastAPI runtime once `creatormitra_app` is activated.
  2. **`creatormitra_app` (`DATABASE_URL`, FastAPI Runtime — Not Yet Created):** Planned role with `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS`. Granted strictly `USAGE ON SCHEMA public`, `SELECT` ONLY on `public.user_roles` and `public.data_sources`, scoped DML (`SELECT, INSERT, UPDATE, DELETE`) on tenant application tables (explicitly excluding `public.alembic_version`; `no DELETE` on `data_deletion_requests`), and `USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public`. Zero DDL or owner privileges.
- **Planned Transaction-Local Tenant Context (`app.current_user_id`):**
  - Authenticated requests will execute `SELECT set_config('app.current_user_id', :user_id, true)` inside explicit SQLAlchemy transactions (`is_local = true` — resets cleanly on commit/rollback with zero connection-pool leakage). Persistent session-level `SET` is strictly prohibited.
  - Planned RLS policies scoped `TO creatormitra_app` will evaluate `NULLIF(current_setting('app.current_user_id', true), '')::uuid` (avoiding PostgreSQL `22P02` empty-string cast errors after `set_config` reset, failing closed to `FALSE` whenever unset).
- **Planned Pre-Authentication & Webhook Isolation *(Phase 4.1.1 Reviewed)*:** Three narrow, parameterized `SECURITY DEFINER` PostgreSQL functions owned by `postgres` (`SET search_path = pg_catalog, public`, `EXECUTE` granted solely to `creatormitra_app` and revoked from `PUBLIC`/`anon`/`authenticated`/`service_role` — **not yet created**) cover OAuth callback provisioning (`resolve_or_provision_instagram_user`), refresh rotation (`rotate_refresh_session_by_hash` with `FOR UPDATE` + active-user validation), and Meta deauthorization (`handle_meta_deauthorize`). Monolithic destructive `handle_meta_data_deletion` and `get_data_deletion_status` `SECURITY DEFINER` functions are **excluded**: deletion executes under RLS-scoped `creatormitra_app` (`app.current_user_id`) + async S3 purge, and deletion status lookup uses `SECURITY INVOKER` RLS (`confirmation_code = NULLIF(current_setting('app.deletion_confirmation_code', true), '')`).
