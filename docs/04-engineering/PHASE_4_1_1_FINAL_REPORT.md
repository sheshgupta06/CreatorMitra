# CreatorMitra — Phase 4.1.1 Test Remediation & Architecture Finalization Report

**Document ID:** `CM-ENG-010`  
**Phase:** Phase 4.1.1 — Test Remediation & Architecture Finalization *(Documentation, Design Review & Test Isolation Only)*  
**Primary References:** [`PHASE_4_1_DATABASE_SECURITY_REPORT.md`](./PHASE_4_1_DATABASE_SECURITY_REPORT.md), [`CURRENT_STATE.md`](./CURRENT_STATE.md), [`SECURITY.md`](./SECURITY.md), [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md), [`ARCHITECTURE.md`](../03-architecture/ARCHITECTURE.md), [`INSTAGRAM_AUTH_ARCHITECTURE.md`](../07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md), [`AUTH_IMPLEMENTATION_PLAN.md`](./AUTH_IMPLEMENTATION_PLAN.md), [`API_SPEC.md`](../03-architecture/API_SPEC.md), [`DECISIONS.md`](../03-architecture/DECISIONS.md)  

---

## 1. Executive Summary

Phase 4.1.1 resolved the two backend unit test failures discovered during Phase 4.1, added `.env`-isolation regression coverage, completed an adversarial security review of the User Role model (`user` vs. `creator`), Super Admin policy (`AD-015`), proposed `SECURITY DEFINER` pre-authentication helpers (`AD-013`), and `creatormitra_app` runtime role / RLS design, and synchronized all eight core architecture and security documents.

- **Unit Tests Fixed & Verified:** `15 passed, 5 skipped` (up from `12 passed, 2 failed, 5 skipped`, including new regression test `test_unit_settings_isolated_from_dotenv_file`); `ruff` (`All checks passed!`) and `mypy` (`36` source files clean) pass with zero errors.
- **Security Design Tightened:** Revoked `user_roles` DML from planned `creatormitra_app` (`SELECT` only), scoped `data_deletion_requests` status lookup to `SECURITY INVOKER` RLS (`app.deletion_confirmation_code`), recommended removal/redesign of the monolithic destructive `handle_meta_data_deletion` (`SECURITY DEFINER`) helper (`FAIL`), and recommended adopting `'user'` as the normal internal role value prior to migration `0003` (awaiting owner approval).
- **Strict Scope Honored:** Zero changes to `.env`, zero Supabase SQL/privileges/roles/RLS changes, zero migration `0003` creation, and zero OAuth code implemented.

---

## 2. Exact Files Inspected

### Backend Code, Config & Tests
- [`backend/app/core/config.py`](../../backend/app/core/config.py)
- [`backend/app/database/session.py`](../../backend/app/database/session.py)
- [`backend/app/models/core.py`](../../backend/app/models/core.py)
- [`backend/app/core/security.py`](../../backend/app/core/security.py)
- [`backend/app/core/logging.py`](../../backend/app/core/logging.py)
- [`backend/app/modules/auth/session_service.py`](../../backend/app/modules/auth/session_service.py)
- [`backend/migrations/env.py`](../../backend/migrations/env.py)
- [`backend/migrations/versions/0001_foundation_baseline.py`](../../backend/migrations/versions/0001_foundation_baseline.py)
- [`backend/migrations/versions/0002_core_auth_and_ingestion_foundation.py`](../../backend/migrations/versions/0002_core_auth_and_ingestion_foundation.py)
- [`backend/pyproject.toml`](../../backend/pyproject.toml)
- [`backend/tests/conftest.py`](../../backend/tests/conftest.py)
- [`backend/tests/test_config.py`](../../backend/tests/test_config.py)
- [`backend/tests/test_health.py`](../../backend/tests/test_health.py)
- [`backend/tests/test_exceptions_and_logging.py`](../../backend/tests/test_exceptions_and_logging.py)
- [`backend/tests/test_database_integration.py`](../../backend/tests/test_database_integration.py)
- [`backend/tests/test_user_isolation.py`](../../backend/tests/test_user_isolation.py)

### Documentation Reviewed & Synchronized
- [`docs/04-engineering/PHASE_4_1_DATABASE_SECURITY_REPORT.md`](./PHASE_4_1_DATABASE_SECURITY_REPORT.md)
- [`docs/04-engineering/CURRENT_STATE.md`](./CURRENT_STATE.md)
- [`docs/04-engineering/SECURITY.md`](./SECURITY.md)
- [`docs/03-architecture/DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md)
- [`docs/03-architecture/ARCHITECTURE.md`](../03-architecture/ARCHITECTURE.md)
- [`docs/07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md`](../07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md)
- [`docs/04-engineering/AUTH_IMPLEMENTATION_PLAN.md`](./AUTH_IMPLEMENTATION_PLAN.md)
- [`docs/03-architecture/API_SPEC.md`](../03-architecture/API_SPEC.md)
- [`docs/03-architecture/DECISIONS.md`](../03-architecture/DECISIONS.md)

---

## 3. Exact Files Modified

### Test Remediation Only *(No Application Logic or `.env` Modified)*
- [`backend/tests/conftest.py`](../../backend/tests/conftest.py) — Added shared `build_isolated_settings(**overrides)` (`_env_file=None`) and updated `test_settings` fixture to use it.
- [`backend/tests/test_config.py`](../../backend/tests/test_config.py) — Updated isolated `Settings(...)` unit instantiations to use `make_isolated_settings` (`_env_file=None`) and added regression test `test_unit_settings_isolated_from_dotenv_file`.
- [`backend/tests/test_database_integration.py`](../../backend/tests/test_database_integration.py) — Updated `pg_engine` fixture to use `build_isolated_settings` and respect `TEST_DATABASE_SSL_MODE` instead of leaking `backend/.env` SSL settings.
- [`backend/tests/test_user_isolation.py`](../../backend/tests/test_user_isolation.py) — Updated `isolated_app_and_db` fixture to use `build_isolated_settings` and respect `TEST_DATABASE_SSL_MODE`.

### Documentation Synchronization & Report
- [`docs/03-architecture/DECISIONS.md`](../03-architecture/DECISIONS.md)
- [`docs/04-engineering/SECURITY.md`](./SECURITY.md)
- [`docs/03-architecture/DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md)
- [`docs/03-architecture/ARCHITECTURE.md`](../03-architecture/ARCHITECTURE.md)
- [`docs/07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md`](../07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md)
- [`docs/04-engineering/AUTH_IMPLEMENTATION_PLAN.md`](./AUTH_IMPLEMENTATION_PLAN.md)
- [`docs/03-architecture/API_SPEC.md`](../03-architecture/API_SPEC.md)
- [`docs/04-engineering/CURRENT_STATE.md`](./CURRENT_STATE.md)
- [`docs/04-engineering/PHASE_4_1_1_FINAL_REPORT.md`](./PHASE_4_1_1_FINAL_REPORT.md) *(created)*

---

## 4. Root Cause of Both Failed Tests

[`Settings`](../../backend/app/core/config.py#L91-L99) declares `SettingsConfigDict(env_file=".env", ...)`. When `pytest` executed from `D:\CreatorMitra\backend`, Pydantic automatically loaded [`backend/.env`](../../backend/.env) (which now holds Supabase `DATABASE_URL` and `DATABASE_SSL_MODE=require`) into every direct `Settings(...)` call that did not pass `_env_file=None`:

1. `tests/test_config.py::test_settings_defaults_and_cors_parsing` asserted `settings.database_ssl_mode == "disable"`, but received `'require'` from `backend/.env`.
2. `tests/test_config.py::test_session_pooler_vs_transaction_pooler_and_migrations_engine_options` created `local_settings = Settings(app_env="development")` and asserted `"connect_args" not in local_opts`, but `local_settings` inherited Supabase `DATABASE_URL` and `DATABASE_SSL_MODE=require` from `backend/.env`, causing `build_sqlalchemy_engine_options(local_settings)` to return `connect_args={"ssl": "require"}`.

---

## 5. Fixes Implemented

1. Created a single DRY factory `build_isolated_settings(**overrides)` inside [`backend/tests/conftest.py`](../../backend/tests/conftest.py#L14-L17) invoking `Settings(_env_file=None, **overrides)` so real Pydantic validation still executes without reading any workspace `.env` file (`config.py` production validation untouched).
2. Updated `test_settings` in [`conftest.py`](../../backend/tests/conftest.py), all unit cases in [`test_config.py`](../../backend/tests/test_config.py), and the isolated PostgreSQL test fixtures in [`test_database_integration.py`](../../backend/tests/test_database_integration.py) and [`test_user_isolation.py`](../../backend/tests/test_user_isolation.py) to construct settings via `build_isolated_settings` (with `TEST_DATABASE_SSL_MODE` preserved for DB fixtures).
3. Added regression test `test_unit_settings_isolated_from_dotenv_file` in [`test_config.py`](../../backend/tests/test_config.py), which writes a temporary `.env` containing Supabase `pooler.supabase.com` and `DATABASE_SSL_MODE=require`, switches CWD to `tmp_path`, confirms `Settings()` loads the `.env` file while `make_isolated_settings(app_env="development")` remains insulated (`database_ssl_mode == "disable"`, default local DSN and CORS).

---

## 6. Before / After Test Results

| Run | Mode / Environment | Passed | Failed | Skipped | Details |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Before (Phase 4.1 Baseline)** | `backend/` default (`backend/.env` present, `TEST_DATABASE_URL` unset) | **12** | **2** | **5** | Failed: `test_settings_defaults_and_cors_parsing`, `test_session_pooler_vs_transaction_pooler_and_migrations_engine_options`; Skipped: 5 DB integration tests (`TEST_DATABASE_URL` unset). |
| **After (Phase 4.1.1 Default Run)** | `backend/` default (`backend/.env` present, `TEST_DATABASE_URL` unset) | **15** | **0** | **5** | All 15 unit/API tests pass (9 in `test_config.py` incl. `.env` regression + 3 in `test_exceptions_and_logging.py` + 3 in `test_health.py`). 5 DB integration tests cleanly skip when `TEST_DATABASE_URL` is unset. |
| **Isolated Local DB Check Attempt** | `TEST_DATABASE_URL` pointing to `localhost:5432/creatormitra_test` | — | — | — | 9 unit tests passed; DB fixture could not connect because local Docker daemon / `creatormitra-postgres` was not running during Phase 4.1.1 (`docker` pipe access denied in sandbox). |

---

## 7. Ruff and Mypy Results

- **`ruff check .` (post-final test edit):** **PASS** (`All checks passed!`)
- **`mypy app tests` (post-final test edit):** **PASS** (`Success: no issues found in 36 source files`)

---

## 8. User Role Architecture Recommendation (`user` vs. `creator`)

- **Current State (`0002` / [`core.py`](../../backend/app/models/core.py#L61)):** `ck_user_roles_valid_role` enforces `role IN ('creator', 'admin')` (`0` rows exist on live Supabase).
- **Evaluation:**
  - `'creator'` couples an authorization/RBAC tier to a product persona ("content creator"), even though not every registered user may be a creator (e.g., team analysts, managers, compliance reviewers, or evaluators).
  - `'user'` cleanly separates **platform access tier** (`'user'` vs. `'admin'`) from **product data state** (whether the account manages `creator_profiles` / Instagram analytics).
- **Recommendation *(Awaiting Owner Approval before Migration `0003`)*:** Standardize the non-admin internal role value to **`'user'`** (replacing `'creator'`) in migration `0003`, updating `ck_user_roles_valid_role` to `CHECK (role IN ('user', 'admin'))` and reserving `'admin'` strictly for the single project-owner Super Admin (`AD-015`). Because Supabase currently has zero application users, switching `'creator' -> 'user'` prior to `0003` introduces zero data-migration risk.

---

## 9. Super Admin Security Review (`AD-015`)

- **`ADMIN_IG_USER_IDS` Configuration:** Server-only environment variable (never hardcoded or logged); startup `model_validator` in Phase 4.2/4.3 must reject >1 ID so at most one canonical owner Instagram `ig_user_id` is authorized. Missing/empty value fails closed to **zero** admin assignments.
- **Single Super Admin DB Guarantee (`0003`):** `CREATE UNIQUE INDEX uq_user_roles_single_admin ON public.user_roles (role) WHERE role = 'admin';` guarantees PostgreSQL enforces <= 1 admin physically.
- **Safe Bootstrapping & Tester Isolation:** Role assignment occurs exclusively inside verified server-side Instagram OAuth provisioning via `hmac.compare_digest(verified_ig_user_id, owner_ig_user_id)`. Meta App Testers, Meta App Developers not matching that single owner ID, and all public users strictly receive the normal user role.
- **No Promotion Surface:** Zero registration role fields (`ConfigDict(extra="forbid")`), zero frontend role UI, and `PATCH /api/v1/admin/users/{id}/role` permanently removed from [`API_SPEC.md`](../03-architecture/API_SPEC.md#L97).
- **Inactive / Deleted User Enforcement:** `get_current_principal` / auth dependencies, `/refresh`, OAuth callback, and admin/sensitive guards (`DELETE /me`, `require_role("admin")`) must verify `users.is_active == True AND users.deleted_at IS NULL` in PostgreSQL rather than trusting stateless JWT claims alone.

---

## 10. `SECURITY DEFINER` Helper-by-Helper Security Verdict

*(Strict static review — zero SQL functions created or executed.)*

| Proposed Helper | Justification & Alternatives | Privileges, Ownership, `search_path`, Input & Injection Review | Abuse, Isolation & Data-Leakage Verdict | **Verdict** |
| :--- | :--- | :--- | :--- | :---: |
| **1. `resolve_or_provision_instagram_user(...)`** *(OAuth Callback)* | **Necessary:** Caller has no `user_id` yet (`social_accounts` requires `app.current_user_id`), and `creatormitra_app` must have zero `INSERT` rights on `user_roles` (`AD-015`). Alternative split lookup + invoker DML works too, but keeping initial user/role creation inside one hardened resolver avoids granting `user_roles` write access to runtime SQL. | Owned by `postgres`; `EXECUTE` only for `creatormitra_app` (`REVOKE ALL` from `PUBLIC`/Supabase roles); `SET search_path = pg_catalog, public`; explicit `public.*` schema qualifiers; static parameterized SQL (no `EXECUTE` dynamic SQL). Validate non-empty `ig_user_id`, valid `account_type`, ciphertext-only `p_encrypted_token`. | **Gap caught in 4.1:** Must revoke `INSERT`/`UPDATE`/`DELETE` on `user_roles` from `creatormitra_app`, verify `is_active` & `deleted_at IS NULL` inside SQL, and **forbid elevating any existing normal user to `'admin'`** via callback parameter. Never return token ciphertext or secrets. | **CONDITIONAL** |
| **2. `rotate_refresh_session_by_hash(...)`** *(Refresh Flow)* | **Necessary:** `/auth/refresh` has no valid access JWT (`app.current_user_id` unset) and reuse detection requires locking the candidate row and atomically revoking all sessions sharing `token_family_id` (`SELECT ... FOR UPDATE`). | Owned by `postgres`; `EXECUTE` solely for `creatormitra_app`; `SET search_path = pg_catalog, public`; static SQL. **Mandatory validation:** enforce `p_token_hash ~ '^[0-9a-f]{64}$'` and `p_new_hash ~ '^[0-9a-f]{64}$'` (`SHA-256` hex only), check `users.is_active` & `deleted_at IS NULL`. | Zero enumeration risk (256-bit preimage space); lock prevents concurrent double-spend races. **Must return zero `user_id`/session fields on reuse detection or failure** and never accept/log plaintext tokens. | **CONDITIONAL** |
| **3. `handle_meta_deauthorize(...)`** *(Meta Webhook)* | **Necessary:** Meta server-to-server webhook arrives with signed `ig_user_id` and no user JWT, requiring `oauth_tokens` + `user_sessions` revocation. | Owned by `postgres`; `EXECUTE` solely for `creatormitra_app`; `SET search_path = pg_catalog, public`; static SQL; validate non-empty `p_ig_user_id`. Caller authenticates HTTP payload via HMAC-SHA256 `signed_request` (`META_APP_SECRET`) first. | Cannot read or return PII/tokens/user IDs (returns boolean/status only). Potential DB-compromise DoS impact is bounded strictly to disconnection (`connection_status = 'revoked'`), with zero data exfiltration or cross-tenant reads. | **CONDITIONAL** |
| **4. `handle_meta_data_deletion(...)` & `get_data_deletion_status(...)`** *(Data Deletion Webhook + Status)* | **Not Strictly Necessary (Redesign Recommended):** Executing multi-table destructive `DELETE FROM users` inside `postgres`-owned `SECURITY DEFINER` bypasses RLS during deletion and cannot orchestrate S3 object purges. Meanwhile, `get_data_deletion_status` needs **zero** `SECURITY DEFINER` because `data_deletion_requests` is non-PII and supports `SECURITY INVOKER` RLS (`confirmation_code = NULLIF(current_setting('app.deletion_confirmation_code', true), '')`). | Keeping monolithic `DELETE` in `postgres`-owned `SECURITY DEFINER` grants arbitrary account erasure via a single `ig_user_id` string if misused and forces hardcoded PL/pgSQL cascades across every future table. | **Recommend Removing Both:** Replace with (a) `creatormitra_app` `INSERT`/`UPDATE` on non-PII `data_deletion_requests`, (b) minimal user-ID resolution + RLS-scoped `creatormitra_app` erasure (`set_config('app.current_user_id', uid, true)`) with S3 cleanup, and (c) `SECURITY INVOKER` RLS on `data_deletion_requests` matched on `app.deletion_confirmation_code` for public status checks. | **FAIL** *(Remove / Redesign)* |

---

## 11. Runtime Role (`creatormitra_app`) and RLS Design Review

| Review Item | Phase 4.1.1 Assessment |
| :--- | :--- |
| **Role Attributes** | `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS` verified sound; `postgres` retains sole table ownership (`rolcreaterole=true`, `rolsuper=false` verified). |
| **Tightened Minimum Privileges** | **Updated in 4.1.1:** `USAGE ON SCHEMA public`; **`SELECT` ONLY** on `public.user_roles` and `public.data_sources`; `SELECT, INSERT, UPDATE, DELETE` on `users`, `user_sessions`, `data_import_jobs`, `social_accounts`, `oauth_tokens`; `SELECT, INSERT, UPDATE` (no `DELETE`) on `data_deletion_requests`; **`REVOKE ALL` on `public.alembic_version`**; `USAGE, SELECT` on public sequences; zero DDL. |
| **Credentials Split (`DIRECT_DATABASE_URL`)** | `backend/.env` currently omits `DIRECT_DATABASE_URL` (only `DATABASE_URL` for `postgres` Pooler is present). Must configure separate `DIRECT_DATABASE_URL` (`postgres`) and `DATABASE_URL` (`creatormitra_app.<project_ref>`) prior to cutover. |
| **Transaction-Local Tenant Context** | Must execute `SELECT set_config('app.current_user_id', :uid, true)` inside explicit SQLAlchemy transaction (`async with db.begin()`) via dedicated `get_authenticated_db` dependency (absent today in `session.py`). Session-level `SET` strictly forbidden. |
| **Safe UUID Casting** | Verified in live preflight: PostgreSQL resets rolled-back `app.current_user_id` to `''`. Every RLS policy must wrap with `NULLIF(current_setting('app.current_user_id', true), '')::uuid` so unset/reset contexts evaluate `NULL` (`FALSE`) instead of throwing `22P02`. |
| **Pooler & Alembic Compatibility** | Supavisor Session Pooler (`:5432`) and Transaction Pooler (`:6543`, with `NullPool` + `statement_cache_size=0`) preserve transaction-local GUCs within explicit `BEGIN...COMMIT` blocks. Alembic stays exclusively on `postgres` (`DIRECT_DATABASE_URL`), embedding `ENABLE ROW LEVEL SECURITY` (`REV-04`) inline on all new tables. **Custom-role routing (`creatormitra_app.<project_ref>`) on Supavisor remains unverified until Phase 4.2 creation.** |

---

## 12. Remaining Risks & Unresolved Decisions

1. **Decision Required Before `0003`:** Owner approval on adopting **`'user'`** (recommended) vs. retaining **`'creator'`** for normal `user_roles.role` entries.
2. **Supavisor Custom-Role Routing Unverified:** `creatormitra_app.<project_ref>` login over Supabase Session Pooler cannot be tested until `creatormitra_app` is created in Phase 4.2.
3. **`DIRECT_DATABASE_URL` Configuration Gap:** `backend/.env` must be split into `DIRECT_DATABASE_URL` (`postgres`) and `DATABASE_URL` (`creatormitra_app`) before Phase 4.2 cutover.
4. **Local Docker Postgres Inactive During Audit:** The 5 isolated DB integration tests skipped in default mode (`TEST_DATABASE_URL` unset) and could not reach `localhost:5432` when tested; re-verify against running `creatormitra-postgres` (`creatormitra_test`) in Phase 4.2.
5. **App-User RLS Not Active Yet:** Live Supabase runs `0002` as `postgres` (`rolbypassrls = true`); only Stage 3B Data API role denial (`PUBLIC`/`anon`/`authenticated`/`service_role`) is currently active.
6. **External Meta Gates:** Canonical `ig_user_id` check (`UD-12`), Meta App Review (Advanced Access), and public HTTPS legal URLs keep public external onboarding at **NO-GO**.

---

## 13. Database Changes Confirmation

**NONE.** Zero local or remote SQL commands, schema edits, role creations, privilege changes, or RLS policy changes were executed.

## 14. Supabase Changes Confirmation

**NONE.** Zero Supabase SQL writes, zero role creation (`creatormitra_app` remains uncreated), zero Dashboard configuration edits, and Stage 3B Data API lockdown remains completely intact.

## 15. Migration 0003 Confirmation

**NOT CREATED & NOT EXECUTED.** Alembic head remains `0002_core_auth_and_ingestion`; no migration `0003` file exists in [`backend/migrations/versions/`](../../backend/migrations/versions/).

---

## 16. Final Readiness Verdict

### Verdict: **CONDITIONAL PASS**

**Rationale:** Phase 4.1.1 successfully eliminated the `.env` test contamination (all 15 unit/API tests, `.env`-isolation regression coverage, `ruff`, and `mypy` pass cleanly with zero violations) and uncovered/corrected high-impact security design gaps before any SQL or OAuth code was written (`user_roles` write revocation for `creatormitra_app`, removal/redesign of `FAIL`-verdict monolithic deletion `SECURITY DEFINER` helpers, `user` vs. `creator` evaluation, and explicit `BROKEN_LINKS=0` sync across all 9 docs). **Conditions before beginning Phase 4.2 execution:**
1. Owner approves normal role value (`'user'` vs. `'creator'`) for migration `0003` and approves Phase 4.2 DB execution (`creatormitra_app` creation + RLS + `0003`).
2. `DIRECT_DATABASE_URL` (`postgres`) is configured before shifting runtime `DATABASE_URL` to `creatormitra_app`, and Supavisor `creatormitra_app.<project_ref>` routing passes read-only preflight verification.
3. All 5 PostgreSQL integration tests are executed against running isolated `creatormitra_test` alongside new Phase 4.2 RLS isolation tests.

---

**Stopped at Phase 4.1.1 completion. Wait for explicit owner approval before starting Phase 4.2.**
