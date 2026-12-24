# CreatorMitra — Phase 4.2 Post-Implementation Security Verification Audit

**Document ID:** `CM-ENG-015`  
**Audit Date:** `2026-12-13`  
**Phase Audited:** Phase 4.2 — Database Foundation Implementation (`0003_instagram_auth_foundation`)  
**Audit Mode:** Strictly Read-Only Verification *(Live Supabase probes executed inside uncommitted `ROLLBACK` transactions; zero schema/permission/code/`.env` modifications)*  
**Primary References:** [`PHASE_4_2_DATABASE_IMPLEMENTATION_REPORT.md`](./PHASE_4_2_DATABASE_IMPLEMENTATION_REPORT.md), [`SUPABASE_SECURITY_LOCKDOWN_FINAL_PLAN.md`](../06-deployment/SUPABASE_SECURITY_LOCKDOWN_FINAL_PLAN.md), [`SUPABASE_STEP_0_VERIFICATION.md`](../06-deployment/SUPABASE_STEP_0_VERIFICATION.md), [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md), [`SECURITY.md`](./SECURITY.md), [`DECISIONS.md`](../03-architecture/DECISIONS.md) (`AD-013`–`AD-015`)

---

## 1. Executive Summary & Check Matrix

An independent, read-only post-implementation security audit was executed against live Supabase PostgreSQL (`17.12` via Supavisor Session Pooler) and the CreatorMitra backend repository after Phase 4.2 completion. All live two-user isolation probes and negative privilege checks were executed strictly under the `creatormitra_app` runtime role (`NOBYPASSRLS`) inside rolled-back transactions, with post-probe row counts confirming `0` persistent test records in all user/application tables.

| # | Audit Objective | Verdict | Key Verified Evidence |
| :-: | :--- | :---: | :--- |
| 1 | Inspect RLS policies for all `9` `public` tables | **PASS** | `9/9` tables have `rowsecurity = true` (`tableowner = postgres`); `12` permissive policies scoped exclusively `TO creatormitra_app`; `alembic_version` has `0` policies (default-deny). |
| 2 | Verify tenant isolation using two synthetic identities | **PASS** | Live Supabase rolled-back `creatormitra_app` probe: unauthenticated `users=0`, `oauth_tokens=0`; User A sees `1` user / `1` session / `1` token (`'gAAAA_a'`); User B sees `1` user / `['gAAAA_b']`. |
| 3 | Confirm User A cannot read or modify User B's records | **PASS** | Bidirectional cross-tenant read/update/delete returned `0` rows (`b_sees_a_*=0`, `a_sees_b_*=0`, `update/delete rowcount=0`); forged `social_accounts` insert rejected (`ProgrammingError`). |
| 4 | Verify transaction-local tenant context behavior | **PASS** | `set_config('app.current_user_id', :uid, true)` binds 36-char UUID inside tx (`guc_inside_tx_len=36`) and clears to `''` after `ROLLBACK` on the same Supavisor connection (`guc_after_rollback=''`). |
| 5 | Confirm tenant-scoped DB operations use `creatormitra_app` | **PASS** | Runtime connection runs as `creatormitra_app` (`rolsuper=False, rolbypassrls=False`, `0` owned tables); `direct_database_url` is restricted solely to `config.py` / Alembic / redaction; `creatormitra_app` DDL & `alembic_version` reads denied (`ProgrammingError`). |
| 6 | Verify `SECURITY DEFINER` `search_path` & `EXECUTE` grants | **PASS** | All `3` functions are `postgres`-owned, `secdef=True`, `proconfig=['search_path=pg_catalog, public']`; `EXECUTE=True` for `creatormitra_app` and `False` for `PUBLIC`, `anon`, `authenticated`, `service_role`. |
| 7 | Review backups & isolated restore test feasibility | **BLOCKED (Restore Host)** / **PASS (Artifacts)** | `.dump` (`21,318` B) & `.sql` (`15,746` B) verified (`pg_restore --list` rc `0`, `47` TOC entries); live isolated restore onto existing Docker `postgres:16-alpine` is blocked by PG `17.12` / `18.4` syntax (`\restrict`, `SET transaction_timeout = 0`). |
| 8 | Inspect Alembic migration status | **PASS** | Live `alembic current` and `public.alembic_version` report `0003_instagram_auth_foundation (head)` matching local `alembic heads`. |
| 9 | Confirm Supabase Data API lockdown remains intact | **PASS (SQL)** / **Dashboard-Confirmed** | `anon`, `authenticated`, `service_role`, `authenticator`, and `PUBLIC` have `USAGE=False, CREATE=False` on `public`, `0` table privileges (`NON_APP_TABLE_PRIVS=[]`), `0` RLS policies, and `EXECUTE=False` on all `3` functions. |
| 10 | Review existing tests & identify missing security coverage | **PASS (Gaps Found)** | `22` backend tests collected; identified `7` security/coverage findings (most notably stateless `require_role` dependency & untested HttpOnly cookie / cross-tenant `UserSession` & `deleted_at` paths). |

**Final Recommendation for Phase 4.3:** **CONDITIONAL GO** *(see [Section 13](#13-final-go--no-go-decision-for-phase-43)).*

---

## 2. Objective 1 — RLS Inspection Across All `9` `public` Tables (**PASS**)

Direct inspection of `pg_tables` joined with `pg_class` (`TABLES_RLS`) and `pg_policies` (`POLICIES`) on live Supabase confirmed all `9` tables in `public` are owned by `postgres` and have RLS enabled (`rowsecurity = True`).

| Table (`public`) | Owner | `rowsecurity` | `relforcerowsecurity` | Policy Count | Policy Names & Enforcement Summary (`TO creatormitra_app`) |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `alembic_version` | `postgres` | `True` | `False` | `0` | Default-deny + zero table privileges for `creatormitra_app` and API roles. |
| `users` | `postgres` | `True` | `False` | `3` | `users_owner_select`, `users_owner_update`, `users_owner_delete`: `id = NULLIF(current_setting('app.current_user_id'::text, true), ''::text)::uuid`. No `INSERT` policy or grant. |
| `user_roles` | `postgres` | `True` | `False` | `1` | `user_roles_owner_select` (`SELECT`): `user_id = NULLIF(current_setting('app.current_user_id'::text, true), ''::text)::uuid`. |
| `user_sessions` | `postgres` | `True` | `False` | `1` | `user_sessions_owner_all` (`ALL`): `user_id = NULLIF(current_setting('app.current_user_id'::text, true), ''::text)::uuid`. |
| `data_sources` | `postgres` | `True` | `False` | `1` | `data_sources_verified_read` (`SELECT`): `(audit_status)::text = 'verified'::text`. |
| `data_import_jobs` | `postgres` | `True` | `False` | `1` | `data_import_jobs_owner_all` (`ALL`): `owner_user_id = NULLIF(current_setting('app.current_user_id'::text, true), ''::text)::uuid`. |
| `social_accounts` | `postgres` | `True` | `False` | `1` | `social_accounts_owner_all` (`ALL`): `owner_user_id = NULLIF(current_setting('app.current_user_id'::text, true), ''::text)::uuid`. |
| `oauth_tokens` | `postgres` | `True` | `False` | `1` | `oauth_tokens_owner_all` (`ALL`): `EXISTS (SELECT 1 FROM social_accounts sa WHERE sa.id = oauth_tokens.social_account_id AND sa.owner_user_id = NULLIF(current_setting('app.current_user_id'::text, true), ''::text)::uuid)`. |
| `data_deletion_requests` | `postgres` | `True` | `False` | `3` | `data_deletion_requests_code_select` (`SELECT`) & `data_deletion_requests_code_update` (`UPDATE`): `confirmation_code = NULLIF(current_setting('app.deletion_confirmation_code'::text, true), ''::text)`; `data_deletion_requests_insert` (`INSERT`): status `IN ('pending', 'completed', 'already_deleted')`. No `DELETE` policy. |

**Negative Policy Check:** Querying `pg_policies` where `NOT ('creatormitra_app' = ANY(roles)) OR array_length(roles, 1) <> 1` returned **`[]` (`0` rows)** — confirming zero permissive policies apply to `PUBLIC`, `anon`, `authenticated`, or `service_role`.

*(Design note: `relforcerowsecurity = False` is expected because `postgres` is migration/schema owner and `creatormitra_app` owns `0` tables and carries `NOBYPASSRLS`.)*

---

## 3. Objectives 2 & 3 — Live Two-User Synthetic Isolation & Cross-Tenant Write Rejection (**PASS**)

Two separate read-only audit runs connected directly to live Supabase as `creatormitra_app` (`DATABASE_URL`), provisioned two synthetic Instagram accounts inside a single transaction (`resolve_or_provision_instagram_user(..., FALSE)`), executed bidirectional tenant checks, and rolled back the transaction (`POST_PROBE_COUNTS` / `FINAL_POST_COUNTS` verified `0` rows in all 8 operational tables afterward):

1. **Pre-Probe Baseline (`postgres` read-only count):** `alembic_version=1`, `users=0`, `user_roles=0`, `user_sessions=0`, `data_sources=0`, `data_import_jobs=0`, `social_accounts=0`, `oauth_tokens=0`, `data_deletion_requests=0`.
2. **Unauthenticated Runtime Context (`app.current_user_id` unset):**
   - `SELECT COUNT(*) FROM public.users` -> **`0`**
   - `SELECT COUNT(*) FROM public.oauth_tokens` -> **`0`**
3. **Direction 1 — User A Context -> User B Context (`ROLLED_BACK_ISOLATION_PROBE`):**
   - Both synthetic accounts received `'user'` role (`roles: ('user', 'user')`).
   - Under `app.current_user_id = User A`: `a_users=1`, `a_sess=1`, `a_tokens=1`.
   - Under `app.current_user_id = User B`:
     - Own row visible: `b_own_user=1`, `b_tokens=['gAAAA_b']`.
     - Cross-tenant visibility of User A: `b_sees_a_user=0`, `b_sees_a_roles=0`, `b_sees_a_sess=0`, `b_sees_a_sa=0`.
     - Cross-tenant `UPDATE` on User A (`users`): **`0` rows affected** (`b_update_a_rowcount=0`).
     - Cross-tenant `DELETE` on User A (`user_sessions`): **`0` rows affected** (`b_delete_a_sess_rowcount=0`).
     - Forged `INSERT` into `public.social_accounts` with `owner_user_id = User A`: rejected with **`ProgrammingError`** (`RLS WITH CHECK` violation inside savepoint).
4. **Direction 2 — User B Session -> User A Context (`BIDIRECTIONAL_AND_PRIV_PROBES`):**
   - Under `app.current_user_id = User A` while User B also had an uncommitted session:
     - `a_own_user=1`, `a_sees_b_user=0`, `a_sees_b_sess=0`, `a_sees_b_sa=0`, `a_tokens=['gAAAA_a']`.
     - Cross-tenant `UPDATE` on User B (`users`): **`0` rows affected** (`a_upd_b_rowcount=0`).
     - Cross-tenant `DELETE` on User B (`user_sessions`): **`0` rows affected** (`a_del_b_sess_rowcount=0`).
5. **Post-Probe Database State (`FINAL_POST_COUNTS`):** Every operational table returned **`0`** (`alembic_version=1`).
6. *(Limitation note: Cross-tenant row probes for `data_import_jobs` on live Supabase were omitted because `data_sources` has `0` rows and `creatormitra_app` lacks `INSERT` privilege on `data_sources`. `data_import_jobs` enforces the identical `owner_user_id` RLS predicate verified in local [`test_rls_and_runtime_role.py`](../../backend/tests/test_rls_and_runtime_role.py).)*

---

## 4. Objective 4 — Transaction-Local Tenant Context Behavior (**PASS**)

Verified both in [`backend/app/database/session.py`](../../backend/app/database/session.py#L86-L112) and live on Supabase Supavisor Session Pooler (`RUNTIME_CONN_CHECK`):

- [`set_tenant_context()`](../../backend/app/database/session.py#L86-L92) and [`open_tenant_transaction()`](../../backend/app/database/session.py#L103-L112) execute `SELECT set_config('app.current_user_id', :uid, true)` (third argument `true` binds scope to the active transaction only).
- Live Supabase probe (`RUNTIME_CONN_CHECK`):
  - Inside transaction after `set_config(..., true)`: `guc_inside_tx_len: 36` (valid UUID string).
  - Immediately after `ROLLBACK` on the exact same pooled connection: `current_setting('app.current_user_id', true)` returned `''` (`guc_after_rollback: "''"`), proving Supavisor pooled connection reuse cannot carry tenant state between requests.

---

## 5. Objective 5 — `creatormitra_app` Runtime Role & Privilege Boundaries (**PASS**)

1. **Live Role Identity & Attributes (`RUNTIME_ROLE_ATTRS` & `RUNTIME_CONN_CHECK`):**
   - `current_user = 'creatormitra_app'`, `session_user = 'creatormitra_app'`, `database = 'postgres'`.
   - `rolsuper = False`, `rolinherit = True`, `rolcreaterole = False`, `rolcreatedb = False`, `rolcanlogin = True`, `rolreplication = False`, `rolbypassrls = False`.
2. **Application Code Separation Audit (`Select-String` across `backend/app/`):**
   - `direct_database_url` appears **only** in [`backend/app/core/config.py`](../../backend/app/core/config.py#L117-L268) (`alembic_database_url` property + startup validators) and [`backend/app/core/logging.py`](../../backend/app/core/logging.py#L31) (`SENSITIVE_KEYS` redaction).
   - Runtime dependencies (`AsyncSessionLocal`, `get_db()`, `open_tenant_transaction()`, `get_active_principal_and_db()`) bind exclusively to `engine` initialized from `DATABASE_URL` (`creatormitra_app`).
3. **Live `creatormitra_app` Table Privileges (`APP_TABLE_PRIVS`) & Negative Denials (`priv_denials`):**
   - `alembic_version`: `(S=False, I=False, U=False, D=False)` — `SELECT` raised **`ProgrammingError`**.
   - `user_roles`: `(S=True, I=False, U=False, D=False)` — `INSERT` raised **`ProgrammingError`**.
   - `data_sources`: `(S=True, I=False, U=False, D=False)` — `INSERT` raised **`ProgrammingError`**.
   - `data_deletion_requests`: `(S=True, I=True, U=True, D=False)` — `DELETE` raised **`ProgrammingError`**.
   - `CREATE TABLE public.should_fail`: raised **`ProgrammingError`** (`schema public CREATE = False`).
   - `users`: `(S=True, I=False, U=True, D=True)` — direct `INSERT` denied (`I=False`).
   - `user_sessions`, `data_import_jobs`, `social_accounts`, `oauth_tokens`: `(S=True, I=True, U=True, D=True)` gated strictly by `TO creatormitra_app` RLS policies.

*(Operational note: [`get_db()`](../../backend/app/database/session.py#L115-L118) still yields an un-scoped session without setting `app.current_user_id`; under `creatormitra_app` + fail-closed RLS this returns `0` tenant rows, though routes should use [`get_active_principal_and_db()`](../../backend/app/core/security.py#L134-L145) or [`open_tenant_transaction()`](../../backend/app/database/session.py#L103-L112) as standard practice.)*

---

## 6. Objective 6 — `SECURITY DEFINER` Function Audit (**PASS**)

Direct inspection of `pg_proc` (`SECURITY_DEFINER_FUNCS`) on live Supabase confirmed exactly `3` `SECURITY DEFINER` functions in `public`:

| Function Name | Owner | `prosecdef` | `proconfig` (`search_path`) | `creatormitra_app` `EXECUTE` | `PUBLIC` / `anon` / `authenticated` / `service_role` |
| :--- | :--- | :---: | :--- | :---: | :---: |
| `public.handle_meta_deauthorize` | `postgres` | `True` | `['search_path=pg_catalog, public']` | `True` | **`False`** (all 4 denied) |
| `public.resolve_or_provision_instagram_user` | `postgres` | `True` | `['search_path=pg_catalog, public']` | `True` | **`False`** (all 4 denied) |
| `public.rotate_refresh_session_by_hash` | `postgres` | `True` | `['search_path=pg_catalog, public']` | `True` | **`False`** (all 4 denied) |

*(Note: PG `17` `postgres` did not allow `SET ROLE creatormitra_app` from a `postgres` session during testing without `WITH SET TRUE`; verified directly by connecting natively via `DATABASE_URL` as `creatormitra_app`.)*

---

## 7. Objective 7 — Backup Review & Isolated Restore Test Feasibility (**PASS Artifacts / BLOCKED Restore Host**)

1. **Backup Integrity Verification (`BACKUP_AUDIT`):**
   - `supabase_pre_0003_public.dump` (outside Git in scratch): **`21,318` bytes**, SHA-256 `877b26fa828d8104a544bc572961a4e418acb3e182520b203218d36d773f2dfd`.
   - `C:\Program Files\PostgreSQL\18\bin\pg_restore.exe --list` (`pg_restore (PostgreSQL) 18.4`) exited **`0`** (`Format: CUSTOM`, `Compression: gzip`, `; Archive created at 2026-12-13 15:38:18`, `; dbname: postgres`, **`; TOC Entries: 47`**).
   - `supabase_pre_0003_public.sql` (outside Git in scratch): **`15,746` bytes**, SHA-256 `f7822a1049ff5f1f16c10475a73f3c982d5c436b468baa1d272a780f2e48713f`.
   - *Minor documentation discrepancy observed:* [`PHASE_4_2_DATABASE_IMPLEMENTATION_REPORT.md`](./PHASE_4_2_DATABASE_IMPLEMENTATION_REPORT.md#L25) notes `41` TOC entries, whereas live `pg_restore --list` reports **`47`** TOC entries.
2. **Isolated Restore Test Feasibility Assessment:**
   - Reading [`supabase_pre_0003_public.sql`](file:///C:/Users/ACER/.gemini/antigravity/brain/1ed5299c-6594-4e68-b630-0f7aa1270981/scratch/supabase_pre_0003_public.sql) confirms it was dumped from PostgreSQL `17.12` using `pg_dump version 18.4`, and contains PostgreSQL 18 `\restrict` meta-command (line 5), PostgreSQL 17+ `SET transaction_timeout = 0;` (line 13), and `CREATE SCHEMA public;` (line 26).
   - The existing local test container in [`docker-compose.yml`](../../docker-compose.yml#L2-L10) (`creatormitra-postgres`) runs **`image: postgres:16-alpine`** (and is currently stopped). Attempting a raw restore of this PG `17.12`/`18.4` backup onto PostgreSQL 16 will fail on `transaction_timeout` / `\restrict` incompatibility.
   - **Verdict:** Backup artifact validity is **PASS**; live isolated restore execution against the current project Docker stack is **BLOCKED** until executed against a disposable **`postgres:17`** or **`postgres:18`** container/database (never against production Supabase or shared host PostgreSQL).

---

## 8. Objective 8 — Alembic Migration Status (**PASS**)

- Live `alembic current` (via `DIRECT_DATABASE_URL`) returned: **`0003_instagram_auth_foundation (head)`**.
- Live `SELECT version_num FROM public.alembic_version` returned: **`0003_instagram_auth_foundation`**.
- Local `alembic heads` and `alembic history` confirmed a clean linear chain:
  `<base> -> 0001_foundation_baseline -> 0002_core_auth_and_ingestion -> 0003_instagram_auth_foundation (head)`.

---

## 9. Objective 9 — Supabase Data API Lockdown Verification (**PASS SQL / Dashboard-Confirmed**)

Verified directly on live Supabase PostgreSQL `17.12`:
- **Schema Privileges (`SCHEMA_PRIVS` & `PUBLIC_PSEUDO`):**
  - `anon`: `(USAGE=False, CREATE=False)`
  - `authenticated`: `(USAGE=False, CREATE=False)`
  - `service_role`: `(USAGE=False, CREATE=False)`
  - `authenticator`: `(USAGE=False, CREATE=False)`
  - `PUBLIC` pseudo-role: `(USAGE=False, CREATE=False)`
  - `creatormitra_app`: `(USAGE=True, CREATE=False)`
  - `postgres`: `(USAGE=True, CREATE=True)`
- **Table Privileges (`NON_APP_TABLE_PRIVS`):** `[]` — zero `SELECT`/`INSERT`/`UPDATE`/`DELETE` privileges on any of the `9` `public` tables for `anon`, `authenticated`, `service_role`, or `authenticator`.
- **Default Privileges (`DEFAULT_ACLS`):** All `postgres` default ACL entries in `public` (`r` tables, `S` sequences, `f` functions) grant exclusively to `postgres`. *(Supabase-managed `supabase_admin` default ACL entries remain unchanged per `REV-03` role boundaries; all CreatorMitra tables are owned by `postgres`.)*
- **Dashboard-Level Toggle Status:** Supabase Dashboard `Enable Data API = Disabled` remains **Dashboard-confirmed** per [`SUPABASE_STEP_0_VERIFICATION.md`](../06-deployment/SUPABASE_STEP_0_VERIFICATION.md) and cannot be independently queried via PostgreSQL SQL.

---

## 10. Objective 10 — Security Test Review & Missing Coverage Analysis (**PASS with Documented Gaps**)

Local suite collection (`pytest --collect-only -q`) confirmed **`22` test cases** across `6` test files (`test_config.py`, `test_database_integration.py`, `test_exceptions_and_logging.py`, `test_health.py`, `test_rls_and_runtime_role.py`, `test_user_isolation.py`). *(Note: Integration tests were not re-run during this audit because local Docker `creatormitra-postgres` is stopped and the audit is read-only; Phase 4.2 Stage G recorded `22 passed, 0 failed, 0 skipped` prior to audit.)*

Review of [`backend/app/core/security.py`](../../backend/app/core/security.py), [`backend/app/database/session.py`](../../backend/app/database/session.py), and the test suite identified **`7` concrete coverage and implementation gaps**:

| ID | Gap / Risk | Severity | Exact Location & Evidence |
| :-: | :--- | :---: | :--- |
| **GAP-01** | **`require_role()` uses stateless JWT instead of active DB guard** | **High** | [`require_role()`](../../backend/app/core/security.py#L148-L163) calls `Depends(get_current_principal)` rather than `get_active_principal_and_db()`. A disabled (`is_active=False`) or soft-deleted (`deleted_at IS NOT NULL`) `'admin'` with a non-expired JWT (up to 15 min TTL) would pass `require_role("admin")` if the route does not separately inject `get_active_principal_and_db`. |
| **GAP-02** | **Hardcoded access cookie name in token extractor & zero cookie-auth tests** | **Medium** | [`extract_bearer_or_cookie_token()`](../../backend/app/core/security.py#L88-L98) hardcodes `request.cookies.get("cm_access_token")` instead of reading `settings.access_cookie_name`. [`test_user_isolation.py`](../../backend/tests/test_user_isolation.py#L188-L275) tests only `Authorization: Bearer ...`, with zero HttpOnly cookie authentication tests. |
| **GAP-03** | **Missing positive admin & `deleted_at` rejection tests in `test_user_isolation.py`** | **Medium** | [`test_user_isolation.py`](../../backend/tests/test_user_isolation.py#L132-L276) tests `is_active=False` (`ACCOUNT_UNAVAILABLE`) and `'user' -> 403` on `/admin-only`, but never tests `'admin' -> 200`, disabled/deleted `'admin' -> 401`, `deleted_at IS NOT NULL`, or `get_active_principal_and_db()` running under `creatormitra_app` (it runs under `TEST_DATABASE_URL` admin role). |
| **GAP-04** | **Missing `UserSession` / `SocialAccount` / `OAuthToken` / `DataSource` cross-tenant write & disabled-user login tests in `test_rls_and_runtime_role.py`** | **Medium** | [`test_rls_and_runtime_role.py`](../../backend/tests/test_rls_and_runtime_role.py#L254-L426) tests `DataImportJob` `INSERT` forgery and pre-auth helpers, but lacks tests for cross-user `UPDATE`/`DELETE` attempts on `UserSession`/`Users`/`SocialAccount`/`OAuthToken`, `DataSource` unverified-row filtering + `INSERT` denial (`42501`), and `resolve_or_provision_instagram_user()` rejecting disabled/deleted users under `creatormitra_app`. |
| **GAP-05** | **Missing positive CSRF pass & `Referer`-fallback tests** | **Low** | [`test_exceptions_and_logging.py`](../../backend/tests/test_exceptions_and_logging.py#L68-L121) tests CSRF failures (`403`), but does not test a valid matching double-submit cookie+header `POST -> 200` or the `Referer`-fallback branch in [`verify_csrf_request()`](../../backend/app/core/security.py#L185-L193). |
| **GAP-06** | **Unauthenticated `data_deletion_requests` insert surface** | **Low** *(Phase 4.3 mitigated)* | `data_deletion_requests_insert` intentionally allows `INSERT TO creatormitra_app` without `app.current_user_id` for Meta's webhook. Must be protected in Phase 4.3 by `signed_request` HMAC-SHA256 verification and strict IP/endpoint rate limiting. |
| **GAP-07** | **Isolated backup restore drill not yet executed on PG 17/18** | **Low** | `supabase_pre_0003_public.dump` is list-verified (`47` entries), but an actual end-to-end restore into a disposable PG `17`/`18` instance has not yet been executed. |

---

## 11. Remaining Security Risks Summary

1. **Application-Layer RBAC Staleness Window (`GAP-01` — High before `/admin` routes exist):** Currently no `/admin` routes exist in the app (`0` user routes mounted yet), so exposure today is zero. However, fixing `require_role()` before Phase 4.3/4.4 admin endpoints are wired is essential to eliminate the 15-minute access-JWT window after deactivation/deletion.
2. **Cookie Extraction & CSRF/Proxy Alignment (`GAP-02`, `GAP-05` — Medium in Phase 4.3):** Same-origin Next.js `/api/v1/*` proxy (`AD-014`) + HttpOnly cookie issuance will exercise `extract_bearer_or_cookie_token()` and `verify_csrf_request()` directly for the first time in Phase 4.3.
3. **Meta Webhook Abuse & Secret Key Rotation Readiness (`GAP-06` — Phase 4.3 Scope):** `signed_request` HMAC verification, Redis rate limits, and `MultiFernet` `TokenVaultService` are Phase 4.3 deliverables and do not exist yet.

---

## 12. Recommended Remediation Plan

1. **Before Mounting Authenticated / Admin Routes in Phase 4.3:**
   - Refactor [`require_role()`](../../backend/app/core/security.py#L148-L163) to resolve the principal through `get_active_principal_and_db()` (reusing DB active/non-deleted verification and authoritative DB role) instead of stateless `get_current_principal()`.
   - Update [`extract_bearer_or_cookie_token()`](../../backend/app/core/security.py#L88-L98) to use `settings.access_cookie_name` rather than a hardcoded string.
2. **During Phase 4.3 Security Test Expansion (against `creatormitra_app` on Docker `creatormitra_test`):**
   - Add HTTP cookie auth tests (`cm_access_token`), CSRF positive double-submit & `Referer`-fallback tests, positive `'admin' -> 200` and disabled/deleted `'admin' -> 401` tests, and `deleted_at IS NOT NULL` tests.
   - Add cross-tenant `UserSession`/`Users`/`SocialAccount`/`OAuthToken` `UPDATE`/`DELETE` tests, `DataSource` `audit_status != 'verified'` + write-denial tests, and disabled/deleted user rejection tests for `resolve_or_provision_instagram_user()`.
3. **Operations / Backup Hygiene:**
   - Update the TOC count typo (`41` -> `47`) if [`PHASE_4_2_DATABASE_IMPLEMENTATION_REPORT.md`](./PHASE_4_2_DATABASE_IMPLEMENTATION_REPORT.md) is revised later, and run one isolated restore drill of `supabase_pre_0003_public.dump` against a disposable `postgres:17` (or `18`) container prior to public onboarding.

---

## 13. Final GO / NO-GO Decision for Phase 4.3

### Decision: **CONDITIONAL GO**

- **Database & RLS Security Foundation:** **GO** — Live Supabase PostgreSQL `17.12` passes every database-layer isolation, role boundary (`creatormitra_app` `NOBYPASSRLS`), transaction-local GUC reset, `SECURITY DEFINER` hardening, Alembic `0003` state, and Data API lockdown check.
- **Conditions Required During Early Phase 4.3 Implementation:**
  1. Remediate `GAP-01` (`require_role` active-DB verification) and `GAP-02` (`settings.access_cookie_name` consistency) as part of Phase 4.3 core auth wiring.
  2. Include `GAP-03`–`GAP-05` security regression coverage alongside the Phase 4.3 Instagram OAuth & cookie session test suite.
  3. Complete a disposable PostgreSQL `17`/`18` isolated restore drill (`GAP-07`) before any non-test user onboarding.

**Audit complete. Zero files modified other than this report; zero database mutations committed. Awaiting owner approval to begin Phase 4.3.**
