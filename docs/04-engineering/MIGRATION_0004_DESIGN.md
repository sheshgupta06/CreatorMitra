# CreatorMitra — Corrective Alembic Migration `0004` Design (`CM-ENG-024`)

**Document ID:** `CM-ENG-024`  
**Updated:** `2026-12-14` *(Security Remediated per Milestone 2A Audit `CM-ENG-027`)*  
**Target Revision:** `0004_restore_platform_auth_foundation` *(revises `0003_instagram_auth_foundation`)*  
**Status:** Remediated Design Specification *(Do NOT create or execute migration yet — awaiting explicit owner approval)*

---

## 1. Exact Inventory of `0003` Removals & Modifications

Inspected verbatim from [`0003_instagram_auth_foundation.py`](../../backend/migrations/versions/0003_instagram_auth_foundation.py) vs [`0002_core_auth_and_ingestion_foundation.py`](../../backend/migrations/versions/0002_core_auth_and_ingestion_foundation.py):

| Object in `public` Schema | Changed by `0003` (`Upgrade`) | Impact Under Blueprint Option 1 |
| :--- | :--- | :--- |
| **`users.email`** | Altered from `NOT NULL` -> `NULL`able; dropped `uq_users_email`; created partial `ix_users_email_non_null` | Platform signup/Google login requires canonical case-insensitive unique email |
| **`users.password_hash`** | **Dropped** (`TEXT`) | Required (`Argon2id` hash) for Email/Password auth |
| **`users.google_sub`** | **Dropped** (`VARCHAR(255)`) + dropped `uq_users_google_sub` | Required for `"Continue with Google"` OIDC subject binding |
| **`users.is_email_verified`** | **Dropped** (`BOOLEAN`) | Required for Email Verification (`§5A`) |
| **`users.ck_users_valid_auth_provider`** | Changed from `('email', 'google')` -> `auth_provider = 'instagram'` | Must forbid `'instagram'` platform login and allow `('email', 'google')` (and `'hybrid'`/`both` if linking) |
| **`user_roles.ck_user_roles_valid_role`** | Changed `'creator'` rows to `'user'`; constraint changed to `('user', 'admin')` | Restore Blueprint `('creator', 'brand', 'admin')` (normalizing `'user'` -> `'creator'`) |
| **`user_roles.uq_user_roles_single_admin`** | Added partial unique index (`WHERE role = 'admin'`) | **Retained (`SEC-03`):** Enforces at most 1 Super Admin; created solely via controlled `postgres` CLI bootstrap |
| **`users` GRANTs (`creatormitra_app`)** | Granted `SELECT, UPDATE, DELETE` only (no `INSERT`, relying on `SECURITY DEFINER`) | Keep pre-auth provisioning inside tightened `SECURITY DEFINER` helpers (zero raw anon `INSERT`) |
| **`resolve_or_provision_instagram_user`** | Created `SECURITY DEFINER` fn that inserts `users(auth_provider='instagram')` on first IG OAuth | **Must be dropped / replaced:** IG OAuth must NEVER create `users` rows |
| **`handle_meta_deauthorize`** | Created `SECURITY DEFINER` fn revoking `social_accounts`, `oauth_tokens`, **AND `user_sessions`** | **Must be updated:** Meta deauthorization must revoke ONLY `social_accounts` + `oauth_tokens`, preserving platform `user_sessions` |
| **`social_accounts`, `oauth_tokens`, `data_deletion_requests`, `user_sessions`, `rotate_refresh_session_by_hash`, `12` RLS policies** | Created & RLS-locked in `0003` | **Fully Preserved & Compatible** with Option 1! |

---

## 2. Pre-Migration Data & Recovery Rules

- **Verified Live Supabase State (`2026-12-13`):** `0` rows in all `8` tables (`users`, `user_roles`, `user_sessions`, `data_sources`, `data_import_jobs`, `social_accounts`, `oauth_tokens`, `data_deletion_requests`). Pre-`0003` backups (`supabase_pre_0003_public.dump`, `supabase_pre_0003_public.sql`) exist in `scratch/`.
- **Defensive Multi-Environment Guard (`Never Synthesize Credentials`):**
  - If `0004` ever runs on a database containing hypothetical `auth_provider = 'instagram'` rows (`users` with `email IS NULL`), `0004` **must NOT invent dummy passwords or fake `@placeholder.invalid` emails as verified accounts**.
  - Instead: preflight migration check fails cleanly (or keeps existing `email` NULLability guarded with a check constraint `email IS NOT NULL OR auth_provider = 'legacy_unclaimed'`) — whereas on verified `0`-row databases (and clean `creatormitra_test`), `email` is cleanly restored as `NOT NULL` with `LOWER(email)` uniqueness!

---

## 3. Target Schema Design for Migration `0004`

### 3.1 `public.users` Alterations
- **Add Columns:**
  - `password_hash TEXT NULL`
  - `google_sub VARCHAR(255) NULL`
  - `is_email_verified BOOLEAN NOT NULL DEFAULT FALSE` *(drop server default after backfill)*
  - `email_verified_at TIMESTAMPTZ NULL`
  - `display_name VARCHAR(255) NULL`
- **Normalize & Constrain `email` and `auth_provider`:**
  - Drop `ix_users_email_non_null` and `ck_users_valid_auth_provider`.
  - Normalize any non-null `email` (`LOWER(btrim(email))`); enforce `ALTER COLUMN email SET NOT NULL` (verified safe with `0` rows; abort pre-check if `NULL` emails exist).
  - Create case-insensitive unique index: `CREATE UNIQUE INDEX uq_users_email_lower ON public.users (LOWER(email))`.
  - Create unique constraint/partial index on Google identity: `CREATE UNIQUE INDEX uq_users_google_sub_non_null ON public.users (google_sub) WHERE google_sub IS NOT NULL`.
  - Set `auth_provider` default `'email'` and recreate check constraint:
    `CHECK (auth_provider IN ('email', 'google'))` *(Note: if an existing email user also links Google, `google_sub` + `password_hash` can both be populated while keeping `auth_provider` as original signup method `'email'` or `'google'`, OR explicitly `'email', 'google', 'both'` — check constraint `CHECK (password_hash IS NOT NULL OR google_sub IS NOT NULL)` ensures no passwordless/Googleless ghost user can ever be inserted!).*

### 3.2 `public.user_roles` Alignment
- Drop `ck_user_roles_valid_role`; migrate any `'user'` rows (`UPDATE public.user_roles SET role = 'creator' WHERE role = 'user'`); recreate:
  `CHECK (role IN ('creator', 'brand', 'admin'))`
- Keep `uq_user_roles_single_admin` (`WHERE role = 'admin'`) permanently enforced. Public/app code never grants `'admin'`; initial Super Admin is provisioned strictly via a controlled server-side CLI (`postgres` role over `DIRECT_DATABASE_URL`).

### 3.3 New Table: `public.user_verification_tokens` (Email Verification & Password Reset)
Replaces volatile single-store tokens with durable, hashed, RLS-locked single-use action tokens:

| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `id` | `UUID` | PK (`pk_user_verification_tokens`) |
| `user_id` | `UUID` | `FK -> public.users.id ON DELETE CASCADE`, `NOT NULL`, indexed |
| `token_type` | `VARCHAR(32)` | `NOT NULL`, `CHECK (token_type IN ('email_verification', 'password_reset'))` |
| `token_hash` | `VARCHAR(64)` | `NOT NULL`, `UNIQUE` (`SHA-256` hex digest; raw token never persisted) |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL`, indexed |
| `used_at` | `TIMESTAMPTZ` | `NULL` (non-null once consumed or superseded) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` |

- **Mandatory Inline RLS (`REV-04`):** `ALTER TABLE public.user_verification_tokens ENABLE ROW LEVEL SECURITY;` + `REVOKE ALL` from `PUBLIC`, `anon`, `authenticated`, `service_role`, `authenticator`.
- Zero permissive table policies needed for `creatormitra_app` (reads/consumptions execute exclusively inside hardened `SECURITY DEFINER` helpers below — preventing accidental token hash exposure through general queries!).

---

## 4. `SECURITY DEFINER` Functions & RLS Updates (`creatormitra_app` `NOBYPASSRLS`)

All `SECURITY DEFINER` functions retain `OWNER TO postgres`, `SET search_path = pg_catalog, public`, strict SQL input validation (regex/length/NULL checks), `REVOKE ALL` from `PUBLIC`/`anon`/`authenticated`/`service_role`/`authenticator`, and `EXECUTE` granted **solely** to `creatormitra_app`:

1. **Drop `public.resolve_or_provision_instagram_user(...)`:** Permanently removes IG-OAuth-based `users` creation.
2. **Add Platform Pre-Auth Helpers (Hardened Parameterized `SECURITY DEFINER`):**
   - `public.register_email_user(p_email TEXT, p_password_hash TEXT, p_display_name TEXT)` *(no `p_role` parameter — `SEC-01`)* -> Validates email syntax & `length(p_password_hash) >= 20`, inserts normalized `users(auth_provider='email', is_email_verified=FALSE)`, and **hardcodes `'creator'`** in `user_roles` (`auth` signup can never assign `'admin'` or `'brand'`).
   - `public.get_platform_user_for_login(p_email TEXT)` -> Validates normalized `LOWER(btrim(p_email))`, excludes `deleted_at IS NOT NULL`, returns at most 1 row (`id, email, password_hash, auth_provider, is_email_verified, is_active, role`). FastAPI always runs `Argon2id` verification (or dummy hash) **before** evaluating `is_email_verified` / `is_active` (`SEC-05`).
   - `public.authenticate_or_provision_google_user(p_google_sub TEXT, p_email TEXT, p_email_verified BOOLEAN, p_display_name TEXT)` (`SEC-02`) -> Strictly requires `p_email_verified IS TRUE` and non-empty `p_google_sub` & valid email. Looks up `google_sub` (`FOR UPDATE`) first; if absent, checks `LOWER(email)` (`FOR UPDATE`): if existing row has `is_email_verified = FALSE`, fails closed (`'unverified_email_collision'`); if existing row has `is_email_verified = TRUE`, **does not auto-merge** and returns `'link_required'`; only if neither exists does it insert `users(auth_provider='google', is_email_verified=TRUE, email_verified_at=v_now)` with hardcoded `'creator'` role.
   - `public.link_google_account_to_user(p_user_id UUID, p_google_sub TEXT, p_google_email TEXT, p_email_verified BOOLEAN)` (`SEC-02`) -> Invoked strictly from authenticated linking flow after recent password re-authentication (`app.current_user_id = p_user_id`), checks `p_email_verified IS TRUE` and `LOWER(p_google_email) = LOWER(user.email)`, binds `google_sub` cleanly (`23505` on duplicate `google_sub` fails closed).
   - `public.issue_user_verification_token(p_user_id UUID, p_token_type TEXT, p_token_hash TEXT, p_expires_at TIMESTAMPTZ)` -> Validates `p_token_type IN ('email_verification', 'password_reset')`, `p_token_hash ~ '^[0-9a-f]{64}$'`, `p_expires_at > clock_timestamp()`, invalidates prior unused tokens of same `(user_id, token_type)` (`used_at = v_now`), inserts new hashed token.
   - `public.consume_user_verification_token(p_token_type TEXT, p_token_hash TEXT, p_new_password_hash TEXT DEFAULT NULL)` -> Atomic `SELECT ... FOR UPDATE` single-use consumption (`used_at IS NULL AND expires_at > clock_timestamp()`), verifies user active & non-deleted; for `'email_verification'` sets `users.is_email_verified = TRUE, email_verified_at = v_now`; for `'password_reset'` validates `length(p_new_password_hash) >= 20`, updates `users.password_hash`, marks remaining unused reset tokens used, and revokes **all** active `user_sessions` (`revoked_reason = 'password_reset'`) inside the same atomic transaction.
3. **Preserve & Fix `public.handle_meta_deauthorize(p_ig_user_id TEXT)` (`SEC-04`):**
   - Remove the `UPDATE public.user_sessions` block so Meta deauthorization revokes **only** `social_accounts.connection_status = 'revoked'` and `oauth_tokens.revoked_at = v_now`, keeping the user's CreatorMitra session intact.
4. **Confirm Post-Login Instagram Association RLS Compatibility (`social_accounts` & `oauth_tokens`):**
   - Once logged in (`app.current_user_id = principal.user_id`), existing `social_accounts_owner_all` and `oauth_tokens_owner_all` RLS policies (`0003`) **already allow** `creatormitra_app` to `SELECT`, `INSERT`, `UPDATE`, and `DELETE` the user's own `social_accounts` and `oauth_tokens` rows without requiring `SECURITY DEFINER`.
   - If User B attempts to connect an `ig_user_id` already owned by User A, `uq_social_accounts_platform_ig_user_id` raises `23505` (`UniqueViolation`), cleanly mapped to `409 Conflict` (`INSTAGRAM_ACCOUNT_ALREADY_LINKED`) without leaking User A's identity across RLS boundaries.
5. **Update `public.rotate_refresh_session_by_hash(...)` (`SEC-06`):**
   - Keep atomic refresh-family rotation and reuse detection intact; update `COALESCE(v_role, 'user'::VARCHAR(32))` fallback to **`'creator'::VARCHAR(32)`** (matching synced [`security.py`](../../backend/app/core/security.py#L132-L133)).
6. **Confirm Narrow `handle_meta_data_deletion` Separation (`Stage 4.3.8`):** Remains scoped to compliance webhooks (`social_accounts`/`oauth_tokens`/IG data & `data_deletion_requests`), implemented when webhooks are built.

---

## 5. Safe Rollback & Backup Recovery Procedure (`0004.downgrade()` & `pg_attver`)

- **Rollback Guard (`0004.downgrade()`):** Cleanly reversible on `0`-row / pre-credential test DBs (`creatormitra_test`). In any environment containing `auth_provider IN ('email', 'google')` rows, `downgrade()` **aborts (`RAISE EXCEPTION`)** rather than dropping credentials.
- **Public-Schema Backup Recovery Scope ([`BACKUP_RESTORE_VERIFICATION_REPORT.md`](./BACKUP_RESTORE_VERIFICATION_REPORT.md)):**
  - Verified on `2026-12-14` against disposable PostgreSQL `18.4`: unmodified `pg_dump` exports from Supabase `17.12` fail on stock PostgreSQL due to Supabase-specific `SET (pg_attver=...)` column options (`raw .dump` `exit 1`, `raw .sql` `exit 3`). Streaming plain `.sql` with `SET (pg_attver=...)` lines excluded restores all `public` tables, constraints, indexes, RLS flags, and `alembic_version` cleanly (`exit 0`).
  - **Distinction & Limitation:** A `pg_dump` of `public` recovers **application tables, RLS, functions, and `alembic_version` only** — it does **not** restore Supabase-managed `auth.*` schemas, database roles (`creatormitra_app` passwords), or project configuration (full instance recovery uses Supabase automated platform snapshots). Original backup files remain unmodified.

---

## 6. Resolved Owner Security Decisions (`SEC-01`–`SEC-06`)

1. **Controlled Admin Bootstrap (`SEC-03`):** Retain `uq_user_roles_single_admin` (`1` Super Admin). Never auto-promote via `ADMIN_EMAILS`; provision the initial admin exclusively through a controlled server-side CLI (`postgres` role via `DIRECT_DATABASE_URL`, failing if an admin already exists). Public signup never accepts or assigns `'admin'`.
2. **Mandatory Email Verification (`SEC-05`):** Email/password signup creates an unverified user; verification (`POST /api/v1/auth/verify-email`) is mandatory before login, protected dashboard routes, or Instagram connection. On `/login`, `Argon2id` password verification always runs **before** evaluating `is_email_verified` / `is_active` to prevent account-state enumeration.
3. **Explicit Google Linking Flow (`SEC-02`):** Require Google's `email_verified = true` claim + OIDC `iss`/`aud`/signature/`nonce` verification. Never auto-link existing unverified email accounts; return `'link_required'` on verified email collision and require authenticated account linking after recent password re-authentication (`POST /api/v1/auth/link/google`).
