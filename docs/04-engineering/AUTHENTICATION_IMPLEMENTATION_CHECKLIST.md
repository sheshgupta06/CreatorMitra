# CreatorMitra — Option 1 Authentication Implementation Checklist (`CM-ENG-029`)

**Document ID:** `CM-ENG-029`  
**Date:** `2026-12-14`  
**Status:** Ready for Human Review & Authorization *(No implementation started)*  
**References:** [`MIGRATION_0004_FINAL_SECURITY_AUDIT.md`](./MIGRATION_0004_FINAL_SECURITY_AUDIT.md), [`BACKUP_RESTORE_VERIFICATION_REPORT.md`](./BACKUP_RESTORE_VERIFICATION_REPORT.md), [`AUTHENTICATION_ARCHITECTURE_CORRECTION_PLAN.md`](./AUTHENTICATION_ARCHITECTURE_CORRECTION_PLAN.md), [`AUTHENTICATION_API_SPEC.md`](../03-architecture/AUTHENTICATION_API_SPEC.md)

---

## Gate 0 — Audit Corrections & Approvals *(Must Complete First)*
- [ ] Approve [`MIGRATION_0004_FINAL_SECURITY_AUDIT.md`](./MIGRATION_0004_FINAL_SECURITY_AUDIT.md) required fixes (`SEC-01` remove `p_role`, `SEC-02` split unverified/verified Google linking, `SEC-03` reject `ADMIN_EMAILS` env auto-promotion in favor of `postgres` CLI bootstrap).
- [ ] Update [`MIGRATION_0004_DESIGN.md`](./MIGRATION_0004_DESIGN.md) to reflect `SEC-01`–`SEC-03` cleanly before writing Alembic revision `0004`.
- [ ] Verify live Supabase state (`0` unexpected rows) and capture + isolate-test pre-`0004` backup (`ON_ERROR_STOP=1` with `pg_attver` filter verified on PG `18.4`).

---

## Stage 2B.1 — Migration `0004_restore_platform_auth_foundation` & Core Models
- [ ] Alter `public.users`: add `password_hash`, `google_sub`, `is_email_verified`, `email_verified_at`, `display_name`; enforce non-null case-insensitive `uq_users_email_lower` (preflight fail-closed if `NULL` emails exist); add partial unique `uq_users_google_sub_non_null`; enforce `auth_provider IN ('email', 'google')` and `CHECK (password_hash IS NOT NULL OR google_sub IS NOT NULL)`.
- [ ] Alter `public.user_roles`: update `'user' -> 'creator'`; enforce `role IN ('creator', 'brand', 'admin')`; retain `uq_user_roles_single_admin`.
- [ ] Create `public.user_verification_tokens` (`id`, `user_id`, `token_type IN ('email_verification', 'password_reset')`, `token_hash UNIQUE`, `expires_at`, `used_at`, `created_at`) + inline `ENABLE ROW LEVEL SECURITY` + `REVOKE ALL` from `PUBLIC`/`anon`/`authenticated`/`service_role`/`authenticator`.
- [ ] Drop `public.resolve_or_provision_instagram_user`; update `public.handle_meta_deauthorize` (keep `user_sessions` alive); update `public.rotate_refresh_session_by_hash` fallback `'user' -> 'creator'`.
- [ ] Add `OWNER TO postgres`, `SET search_path = pg_catalog, public`, `creatormitra_app`-only `EXECUTE` functions:
  - `register_email_user(p_email, p_password_hash, p_display_name)` *(hardcodes `'creator'`, never `'admin'`)*
  - `get_platform_user_for_login(p_email)`
  - `authenticate_or_provision_google_user(p_google_sub, p_email, p_email_verified, p_display_name)` *(rejects unverified collisions & returns `'link_required'` on verified collision)*
  - `link_google_account_to_user(p_user_id, p_google_sub, p_google_email, p_email_verified)`
  - `issue_user_verification_token(p_user_id, p_token_type, p_token_hash, p_expires_at)`
  - `consume_user_verification_token(p_token_type, p_token_hash, p_new_password_hash)` *(atomic `FOR UPDATE`, password reset revokes all `user_sessions`)*
- [ ] Ensure `0004.downgrade()` aborts (`RAISE EXCEPTION`) if populated email/Google rows exist.
- [ ] Update [`backend/app/models/core.py`](../../backend/app/models/core.py) (`User`, `UserRole`, `UserVerificationToken`) & [`backend/app/core/security.py`](../../backend/app/core/security.py#L132-L133) fallback `'creator'`.
- [ ] Test full `0004` upgrade/downgrade, `SEC-01` escalation denial, `user_verification_tokens` RLS lock, and `creatormitra_app` integration on isolated `creatormitra_test` BEFORE applying to Supabase.

---

## Stage 2B.2 — Dependencies, Settings & Log Hygiene
- [ ] Add `argon2-cffi` to `backend/requirements.txt` and verify `.venv`.
- [ ] Add validated settings in `config.py`: Google OIDC (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`), Email provider (`EMAIL_PROVIDER`, `EMAIL_FROM_ADDRESS`, `RESEND_API_KEY` / SMTP), `FRONTEND_BASE_URL` (fail closed in staging/production).
- [ ] Verify NO `ADMIN_EMAILS` auto-promotion setting exists; document `backend/scripts/bootstrap_super_admin.py` CLI (`DIRECT_DATABASE_URL` / `postgres` only, fails if admin already exists).
- [ ] Add `"code_verifier"`, `"nonce"`, `"verification_token"`, `"reset_token"`, `"id_token"` checks to [`logging.py`](../../backend/app/core/logging.py) tests.

---

## Stage 2B.3 — Redis Single-Use State Store & Rate Limiter (`4.3.3`)
- [ ] Implement Redis `GETDEL` single-use state store (`600s` TTL) supporting both `google_login` (PKCE `code_verifier` + `nonce_hash`) and post-login `instagram_connect` (`owner_user_id` + `nonce_hash`).
- [ ] Implement open-redirect-safe `sanitize_next_path()`.
- [ ] Implement Redis sliding/fixed-window rate limiter returning `429 RATE_LIMITED` + `Retry-After` (`login`, `signup`, `forgot-password`, `reset-password`, `verify-email`, `google`, `refresh`, `instagram/connect`).

---

## Stage 2B.4 — Platform Auth Services & Endpoints (`No Meta Login Mixing`)
- [ ] `PasswordService` (`Argon2id`, `min_length >= 10`, `max_length = 128`, constant-time dummy hash).
- [ ] `EmailService` abstraction (fail-closed missing config in prod; local dev/test capture sink).
- [ ] `GoogleOAuthClient` (`OIDC + PKCE S256`, `iss`/`aud`/`exp`/`nonce`/`email_verified=true` checks).
- [ ] `PlatformAuthService` & routes under `/api/v1/auth`:
  - `POST /signup`, `POST /verify-email`, `POST /login` *(verify password BEFORE `is_email_verified`/`is_active` check)*, `POST /forgot-password` *(anti-enumeration `202`)*, `POST /reset-password` *(atomic revoke all sessions)*, `POST /refresh` *(existing `SessionService`)*, `POST /logout`, `POST /logout-all`, `GET /google`, `GET /google/callback`, `POST /link/google` *(authenticated verified re-auth)*, `GET /me`.
- [ ] Controlled CLI script `bootstrap_super_admin.py` (uses `DIRECT_DATABASE_URL` / `postgres` only; creates verified admin or grants `'admin'` cleanly respecting `uq_user_roles_single_admin`).

---

## Stage 2B.5 — Post-Login Instagram Connection & Frontend Flows
- [ ] Wire `POST /api/v1/instagram/connect`, `GET /api/v1/instagram/callback`, `GET /api/v1/instagram/status`, `DELETE /api/v1/instagram/disconnect` strictly for verified authenticated users (`get_active_principal_and_db` + `is_email_verified`), preserving [`TokenVaultService`](../../backend/app/modules/auth/token_vault.py) (`MultiFernet`), `SessionService`, and provider-abstracted Meta integration (`Unified Login` compatibility checked separately before enabling).
- [ ] Configure Next.js `/api/v1/*` edge proxy ([`next.config.ts`](../../frontend/next.config.ts)), `X-CSRF-Token` + single-flight refresh in [`api-client.ts`](../../frontend/src/lib/api-client.ts), and frontend pages (`/signup`, `/login`, `/forgot-password`, `/reset-password`, `/verify-email`, `/dashboard`, `/instagram-connect`, `InstagramConnectionStatus`).
- [ ] Execute full backend (`ruff`, `mypy`, `pytest` against `creatormitra_test` under `creatormitra_app`) and frontend (`typecheck`, `lint`, `build`, `vitest`, Playwright responsive/auth E2E) verification before Phase 4 / Milestone 3.
