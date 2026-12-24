# CreatorMitra — Migration `0004` & Option 1 Auth Final Security Audit (`CM-ENG-027`)

**Document ID:** `CM-ENG-027`  
**Audit Date:** `2026-12-14`  
**Scope:** Strictly Read-Only Security & Architecture Audit (zero code, migration, `.env`, or live DB edits)  
**Primary Audited Inputs:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf), [`MIGRATION_0004_DESIGN.md`](./MIGRATION_0004_DESIGN.md) (`CM-ENG-024`), [`AUTHENTICATION_ARCHITECTURE_CORRECTION_PLAN.md`](./AUTHENTICATION_ARCHITECTURE_CORRECTION_PLAN.md) (`CM-ENG-023`), [`AUTHENTICATION_API_SPEC.md`](../03-architecture/AUTHENTICATION_API_SPEC.md) (`CM-ARC-006`), [`0001`](../../backend/migrations/versions/0001_foundation_baseline.py)–[`0003`](../../backend/migrations/versions/0003_instagram_auth_foundation.py), [`session_service.py`](../../backend/app/modules/auth/session_service.py), [`token_vault.py`](../../backend/app/modules/auth/token_vault.py), [`security.py`](../../backend/app/core/security.py), [`logging.py`](../../backend/app/core/logging.py)

**Final Audit Verdict:** **`CONDITIONAL`**  
*(Architecture direction, backup recoverability via filtered PG `18.4` SQL, RLS foundation, `SessionService`, and `TokenVaultService` are sound — **but 3 explicit design defects (`SEC-01`, `SEC-02`, `SEC-03`) discovered in [`MIGRATION_0004_DESIGN.md`](./MIGRATION_0004_DESIGN.md) MUST be corrected before writing or executing Migration `0004` SQL.**)*

---

## 1. Executive Summary Matrix

| Review Domain | Severity | Status | Summary Finding |
| :--- | :---: | :---: | :--- |
| **`SEC-01`: `register_email_user(..., p_role)` Escalation Surface** | **CRITICAL** | **FAIL** | Draft `MIGRATION_0004_DESIGN.md` §4.2 includes `p_role TEXT DEFAULT 'creator'`. Remove `p_role` completely; hardcode `'creator'` inside SQL. |
| **`SEC-02`: Google Account Linking & Takeover Guard** | **HIGH** | **FAIL** | Owner Decision #3 forbids silent merge during unauthenticated Google login. Must split into `authenticate_or_provision_google_user` (reject verified email collision with `link_required`) + authenticated `link_google_account_to_user`. |
| **`SEC-03`: Admin Auto-Promotion (`ADMIN_EMAILS`) vs CLI Bootstrap** | **HIGH** | **FAIL** | Draft `0004` §6 references `ADMIN_EMAILS`; Owner Decision #1 prohibits auto-promotion from env email. Must enforce `postgres`-owned CLI bootstrap only + retain `uq_user_roles_single_admin`. |
| **`SEC-04`: `SECURITY DEFINER` Structural Controls** | **HIGH** | **CONDITIONAL** | Draft covers `OWNER TO postgres`, `SET search_path = pg_catalog, public`, and `creatormitra_app`-only `EXECUTE`; must also add regex/length SQL input validation, drop `resolve_or_provision_instagram_user`, and fix `handle_meta_deauthorize`. |
| **`SEC-05`: Login Enumeration & Password Verification Order** | **MEDIUM** | **CONDITIONAL** | Verify `Argon2id` (or dummy hash) **before** checking `is_email_verified`/`is_active` so unverified accounts cannot be enumerated without valid credentials. |
| **`SEC-06`: Runtime Role Fallback Alignment (`core/security.py`)** | **MEDIUM** | **CONDITIONAL** | [`security.py`](../../backend/app/core/security.py#L132-L133) & `rotate_refresh_session_by_hash` currently fall back to `'user'` (per `0003`); must sync to `'creator'` in `0004` milestone. |
| **`SEC-07`: Password Hashing (`Argon2id`) & Reset Token Hygiene** | **HIGH** | **PASS (Design)** | Argon2id (`time>=3`, `mem>=64MiB`), SHA-256 `user_verification_tokens`, atomic `FOR UPDATE` single-use consumption, session-family revocation on reset. |
| **`SEC-08`: Verification Token Replay & Log Redaction** | **HIGH** | **PASS (With Guard)** | Extend `logging.py` with `"code_verifier"`, `"nonce"` alongside existing `"token"`/`"password"` scrubbers. |
| **`SEC-09`: `SessionService` & `TokenVaultService` Preservation** | **HIGH** | **PASS** | [`session_service.py`](../../backend/app/modules/auth/session_service.py) & [`token_vault.py`](../../backend/app/modules/auth/token_vault.py) (`MultiFernet`) remain untouched and 100% compatible. |
| **`SEC-10`: Meta Deauth Isolation & Post-Login IG RLS** | **HIGH** | **PASS (After `0004` Fix)** | `0004` updates `handle_meta_deauthorize` to keep platform `user_sessions` alive; `social_accounts_owner_all` + `oauth_tokens_owner_all` already protect IG tokens under `creatormitra_app`. |
| **`SEC-11`: Rate Limiting (`Redis`) & Generic Errors** | **MEDIUM** | **NOT VERIFIED *(Pending `4.3.3`)* ** | Not implemented yet; mandatory Redis limits (`login`, `signup`, `forgot-password`, `reset-password`, `verify-email`, `google`, `refresh`) required before routing launch. |
| **`SEC-12`: Upgrade (`0003->0004`), Rollback & Backup Safety** | **HIGH** | **CONDITIONAL** | Live DB has `0` rows (verified); raw `.dump`/`.sql` fail on stock PG due to `pg_attver`, whereas filtered `.sql` restores `100%` cleanly (`6/6` RLS tables verified). Rollback must abort if populated. |

---

## 2. Area-by-Area Deep Security Audit

### A. PostgreSQL `SECURITY DEFINER` & RLS Review
1. **Ownership & Grants (`PASS` in baseline `0003`, mandatory for `0004`):**
   - Every `0004` function MUST execute `ALTER FUNCTION ... OWNER TO postgres;`, `REVOKE ALL ON FUNCTION ... FROM PUBLIC, anon, authenticated, service_role, authenticator;`, and `GRANT EXECUTE ON FUNCTION ... TO creatormitra_app;`.
   - Every function MUST declare `SECURITY DEFINER` and `SET search_path = pg_catalog, public` (`proconfig` verified identically on existing `0003` functions in live Supabase).
2. **Privilege Escalation Finding (`SEC-01` — `CRITICAL / FAIL`):**
   - [`MIGRATION_0004_DESIGN.md`](file:///d:/CreatorMitra/docs/04-engineering/MIGRATION_0004_DESIGN.md#L85) drafted `public.register_email_user(p_email TEXT, p_password_hash TEXT, p_display_name TEXT, p_role TEXT DEFAULT 'creator')`.
   - **Mandatory Fix:** Remove `p_role` completely. Signature becomes `register_email_user(p_email TEXT, p_password_hash TEXT, p_display_name TEXT)` and `INSERT INTO public.user_roles (id, user_id, role, assigned_at) VALUES (gen_random_uuid(), v_user_id, 'creator', v_now);`.
   - Retain `uq_user_roles_single_admin` (`WHERE role = 'admin'`). Create first admin strictly via controlled server-side CLI (`DIRECT_DATABASE_URL` / `postgres`) checking `NOT EXISTS (SELECT 1 FROM public.user_roles WHERE role = 'admin')`.
3. **Google Identity & Account Takeover Prevention (`SEC-02` — `HIGH / FAIL`):**
   - **Unauthenticated `authenticate_or_provision_google_user`:**
     - Requires `p_email_verified IS TRUE` and non-empty `p_google_sub` & valid `p_email`.
     - Step 1: Match `google_sub` (`FOR UPDATE`). Verify `is_active = TRUE` and `deleted_at IS NULL`.
     - Step 2: If no `google_sub` match, check `LOWER(email) = LOWER(btrim(p_email))` (`FOR UPDATE`).
       - If found with `is_email_verified = FALSE` -> return status `'unverified_email_collision'` (**fail closed, zero link/overwrite**).
       - If found with `is_email_verified = TRUE` -> return status `'link_required'` (**fail closed, zero automatic merge!** User must authenticate with Email+Password and trigger explicit authenticated linking).
     - Step 3: Neither exists -> insert `users(auth_provider='google', is_email_verified=TRUE, email_verified_at=v_now, google_sub=p_google_sub)` + `user_roles('creator')`.
   - **Authenticated `link_google_account_to_user(p_user_id UUID, p_google_sub TEXT, p_google_email TEXT, p_email_verified BOOLEAN)`:**
     - Called only when verified active session matches `p_user_id`, recent password re-authentication passed, `p_email_verified IS TRUE`, and `LOWER(p_google_email) = LOWER(existing_user.email)` (or verified explicit user consent). Protected by `uq_users_google_sub_non_null` preventing duplicate Google links across accounts.
4. **Input Validation & Transaction Boundaries (`CONDITIONAL`):**
   - Validate all function inputs in SQL before querying/updating: email regex/non-empty (`<= 320` chars), `p_token_hash ~ '^[0-9a-f]{64}$'`, `p_token_type IN ('email_verification', 'password_reset')`, `p_new_expires_at > clock_timestamp()`, non-empty `p_password_hash` (`>= 20` chars).
   - `consume_user_verification_token`: `SELECT ... FOR UPDATE`, check `used_at IS NULL AND expires_at > clock_timestamp()`, mark `used_at = v_now` + mark all other unused tokens of same `(user_id, token_type)` as `used_at = v_now`, and on `'password_reset'` update `users.password_hash` + `UPDATE public.user_sessions SET revoked_at = v_now, revoked_reason = 'password_reset' WHERE user_id = ... AND revoked_at IS NULL` in **one atomic transaction**.
5. **RLS Interaction (`PASS`):**
   - `public.user_verification_tokens` has `ENABLE ROW LEVEL SECURITY` + `REVOKE ALL` from `PUBLIC`/`anon`/`authenticated`/`service_role` + **zero** `creatormitra_app` table policies -> hashes cannot be `SELECT`ed directly by runtime queries.
   - `public.users`, `user_sessions`, `social_accounts`, `oauth_tokens`, `data_import_jobs` keep strict `owner_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid` RLS policies.

### B. Password Security
- **Hashing (`PASS` — Planned `argon2-cffi`):** `PasswordHasher(time_cost=3, memory_cost=65536, parallelism=1)` (`Argon2id`), enforcing `min_length=10` (or `>=8` per policy) and `max_length=128` (prevents CPU DoS), transparent `check_needs_rehash()` upgrade on login, and constant-time dummy verification (`ph.verify(DUMMY_ARGON2_HASH, password)`) when email does not exist or account is Google-only (`password_hash IS NULL`).
- **Verification Order (`SEC-05`):** Always run `Argon2id` verify BEFORE testing `is_email_verified` / `is_active` so wrong-password attackers always get `401 Invalid email or password.` and cannot probe unverified/disabled account status.
- **Forgot/Reset Security (`PASS`):** Anti-enumeration uniform `202` response on `POST /api/v1/auth/forgot-password`; `15`–`30` minute reset token TTL; revoking all active `user_sessions` on password reset completion.
- **Rate Limiting (`SEC-11` — `NOT VERIFIED`):** Sliding/fixed-window Redis limits required before routes mount (`login`, `signup`, `forgot-password`, `reset-password`, `verify-email`, `google`, `refresh`).

### C. Verification & Reset Token Security
- **Generation & Storage (`PASS`):** `secrets.token_urlsafe(32)` (256-bit CSPRNG); persisted strictly as `hashlib.sha256(raw.encode("utf-8")).hexdigest()`; expiry `24h` (`email_verification`) / `30m` (`password_reset`).
- **Atomic Single-Use & Replay Prevention (`PASS`):** `SELECT ... FOR UPDATE` in `consume_user_verification_token` prevents concurrent race double-consumption; `used_at` + superseding previous unused tokens prevents replay.
- **Logging Hygiene (`SEC-08` — `PASS With Guard`):** Existing `SENSITIVE_KEYS` in [`logging.py`](../../backend/app/core/logging.py) scrubs `"password"`, `"token"` substrings (`verification_token`, `reset_token`, `id_token`, `password_hash`); add `"code_verifier"` and `"nonce"` explicitly during Milestone 2B.

### D. Meta Isolation, SessionService, TokenVaultService & Migration Safety
- **SessionService (`PASS`):** Untouched; SHA-256 refresh hashing + `token_family_id` reuse detection works identically for Email/Google sessions.
- **TokenVaultService (`PASS`):** Untouched (`MultiFernet`); encrypts/decrypts/rotates post-login `oauth_tokens`.
- **Meta Deauthorization Isolation (`SEC-10`):** `0004` drops `resolve_or_provision_instagram_user` and updates `handle_meta_deauthorize` to remove `UPDATE public.user_sessions`, ensuring Meta token revocation does NOT terminate CreatorMitra platform sessions.
- **Migration `0003 -> 0004` & Rollback (`SEC-12` — `CONDITIONAL`):**
  - Live Supabase verified (`2026-12-13`/`14`): `0` rows in all `8` `public` tables and `0` rows in `auth.users`.
  - `0004.upgrade()` must include a preflight assertion failing closed if unexpected `NULL` emails exist (`RAISE EXCEPTION`).
  - `0004.downgrade()` must **abort** (`RAISE EXCEPTION`) if any rows with `auth_provider IN ('email', 'google')` exist (`0`-row test DBs only), preventing silent credential destruction.
  - Pre-`0004` backup & filtered isolated restore check mandatory before live execution (see [`BACKUP_RESTORE_VERIFICATION_REPORT.md`](./BACKUP_RESTORE_VERIFICATION_REPORT.md)).

---

## 3. Required Corrective Actions Before Verdict Moves from `CONDITIONAL` to `READY`

1. Update [`MIGRATION_0004_DESIGN.md`](./MIGRATION_0004_DESIGN.md) to remove `p_role` from `register_email_user` (`SEC-01`), split Google unauthenticated login (`link_required` on verified collision) from authenticated `link_google_account_to_user` (`SEC-02`), and replace `ADMIN_EMAILS` with the `postgres` CLI bootstrap (`SEC-03`).
2. Add `security.py` fallback `'user' -> 'creator'` and `logging.py` (`code_verifier`, `nonce`) updates to Milestone 2B implementation scope (`SEC-06`, `SEC-08`).
3. Capture and restore-test a clean pre-`0004` backup using the verified filtered-SQL workflow in [`BACKUP_RESTORE_VERIFICATION_REPORT.md`](./BACKUP_RESTORE_VERIFICATION_REPORT.md) before touching live Supabase.
