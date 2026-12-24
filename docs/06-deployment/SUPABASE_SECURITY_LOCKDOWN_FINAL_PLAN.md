# CreatorMitra — Supabase Security Lockdown Final Execution & Sign-Off Plan

**Document ID:** `CM-OPS-007`  
**Stage:** Stage 3A.2 Final Pre-Execution Gate *(Documentation-Only — Awaiting Explicit Authorization)*  
**Supersedes / Finalizes:** Incorporates all `REV-01`–`REV-07` corrections from [`SUPABASE_SECURITY_LOCKDOWN_REVIEW.md`](./SUPABASE_SECURITY_LOCKDOWN_REVIEW.md) (`CM-OPS-006`) into [`SUPABASE_SECURITY_LOCKDOWN_PLAN.md`](./SUPABASE_SECURITY_LOCKDOWN_PLAN.md) (`CM-OPS-005`).  
**Evidence Audit:** [`SUPABASE_PRE_MIGRATION_SECURITY_AUDIT.md`](./SUPABASE_PRE_MIGRATION_SECURITY_AUDIT.md) (`CM-OPS-004`)  
**Target Environment:** Supabase Managed PostgreSQL `17.12` (`aws-1-ap-southeast-2`, Session Pooler `:5432`)

---

## 1. Review Corrections Applied (`REV-01` through `REV-07`)

| Review ID | Severity | Resolution Incorporated Into Final Plan |
| :--- | :--- | :--- |
| **`REV-01`** | **Critical** | Removed blanket `DISABLE ROW LEVEL SECURITY` + `GRANT ALL ... TO anon, authenticated, service_role` rollback. Restricted schema/default-ACL rollback strictly to verified empty `public` schema (`0` tables) *after* controlled `alembic downgrade base` with explicit data-loss warning. |
| **`REV-02`** | **High** | Moved Supabase Dashboard Data API lockdown (`Disable Data API` / unexpose `public` & `graphql_public`) to **Step 0** as a mandatory gate before Step 1 and Step 2 migrations. |
| **`REV-03`** | **High** | Removed `ALTER DEFAULT PRIVILEGES FOR ROLE supabase_admin` from automated `postgres` execution; explicitly documented role boundary (`postgres` has `rolsuper = false` and no `supabase_admin` membership). |
| **`REV-04`** | **Medium** | Documented mandatory re-execution of Step 3 RLS lockdown after any `0002` `downgrade`/`upgrade` cycle, and enforced embedding `ENABLE ROW LEVEL SECURITY` inside every future table-creating migration (`0003`+). |
| **`REV-05`** | **Medium** | Added `ALTER DEFAULT PRIVILEGES ... REVOKE ALL ON TYPES FROM PUBLIC, anon, authenticated, service_role;` in Step 1 and upgraded Step 3A `REVOKE ALL ON ALL FUNCTIONS` to PostgreSQL 17 `ALL ROUTINES IN SCHEMA public`. |
| **`REV-06`** | **Low** | Updated Step 4 negative probes (`SET LOCAL ROLE anon/authenticated/service_role`) to execute in separate isolated transactions with `ROLLBACK` on `42501` (`InsufficientPrivilegeError`). |
| **`REV-07`** | **Low** | Added explicit Step 4 catalog assertion verifying zero `=` (`PUBLIC`) `=X` entries remain in `pg_default_acl` (`b'f'`) and `role_routine_grants`. |

---

## 2. Authoritative 5-Step Execution Runbook

| Step | Executor | Action | Gate / Expected Outcome |
| :--- | :--- | :--- | :--- |
| **Step 0** | Supabase Admin (Dashboard UI) | Disable **Data API** (or remove `public` & `graphql_public` from Exposed schemas) in Project Settings; confirm Supabase Auth remains unused (`AD-012`). | **Mandatory prerequisite:** `public` unexposed via PostgREST before creating any tables. |
| **Step 1** | `postgres` (FastAPI/Alembic DSN) | Run Step 1 transactional SQL from [`SUPABASE_SECURITY_LOCKDOWN_PLAN.md`](./SUPABASE_SECURITY_LOCKDOWN_PLAN.md#step-1--postgresql-schema--default-acl-lockdown-execute-as-postgres-before-migrations) (`REVOKE ALL ON SCHEMA public`, `GRANT USAGE, CREATE ON SCHEMA public TO postgres`, `ALTER DEFAULT PRIVILEGES` for `TABLES`, `SEQUENCES`, `FUNCTIONS`, `TYPES`). | Only `postgres` retains `USAGE`/`CREATE` on `public`; zero Data API / `PUBLIC` defaults remain. |
| **Step 2** | `postgres` (Alembic CLI) | Execute `alembic upgrade head` (`0001_foundation_baseline` → `0002_core_auth_and_ingestion`), `alembic current`, and `alembic check`. | `alembic_version`, `users`, `user_roles`, `user_sessions`, `data_sources`, `data_import_jobs` created in `public`; `alembic check` clean. |
| **Step 3** | `postgres` | Run Step 3 transactional SQL (`REVOKE ALL ON ALL TABLES/SEQUENCES/ROUTINES IN SCHEMA public FROM PUBLIC, anon, authenticated, service_role` + `ENABLE ROW LEVEL SECURITY` on all 6 `public` tables). | All 6 tables have `relrowsecurity = true`, `relforcerowsecurity = false`, and zero `anon`/`authenticated`/`service_role`/`PUBLIC` grants. |
| **Step 4** | `postgres` | Run Step 4 verification suite (catalog queries + isolated `anon`/`authenticated`/`service_role` denial probes + rolled-back `postgres` CRUD probe + `alembic check`). | Zero stop conditions triggered; FastAPI/Alembic CRUD verified operational and Data API roles denied. |

---

## 3. Prerequisites & Non-Modification Guarantees

- **Untouched Managed Schemas:** `auth`, `storage`, `realtime`, `vault`, `extensions`, `graphql`, `graphql_public`, and `pgbouncer` are never modified by SQL.
- **FastAPI & Alembic Compatibility (`AD-011`, `AD-012`):** `postgres` retains table ownership, `USAGE` + `CREATE` on `public`, and `rolbypassrls = true`, preserving SQLAlchemy queries and Alembic `upgrade`/`check`/`downgrade`.
- **No Unapproved Changes Yet:** Zero SQL, zero Dashboard changes, zero Alembic migrations (`0001`–`0003`), zero code edits, and zero secret disclosures occurred in preparing this final plan.

---

## 4. Final Authorization Gate & Execution Progress

| Stage | Status | Execution Notes |
| :--- | :--- | :--- |
| **Step 0 (Dashboard Data API)** | **User-Confirmed *(Disabled)*** | Manually disabled by user in Supabase Dashboard; recorded in [`SUPABASE_STEP_0_VERIFICATION.md`](./SUPABASE_STEP_0_VERIFICATION.md). |
| **Step 1 (`public` & Default ACL Lockdown)** | **PARTIAL PASS *(Schema & `f`/`r`/`S` Locked; `'T'` Row Absent)*** | Executed `1A`–`1F` as `postgres` on `PostgreSQL 17.12` (`aws-1-ap-southeast-2.pooler.supabase.com:5432`). `public` schema (`USAGE=False, CREATE=False` for `public`, `anon`, `authenticated`, `service_role`, `authenticator`; `postgres=(True, True)`) and `pg_default_acl` for `'f'`, `'r'`, `'S'` (`{postgres=.../postgres}`) verified locked. Read-only check (`task-1016`) found `pg_default_acl` has **no `defaclobjtype = 'T'` row** (`acldefault('T', oid)` remains `{=U/postgres,postgres=U/postgres}`). |
| **Step 2 (Alembic `0001` & `0002`)** | **PASS *(Executed 2026-12-13T06:32Z)*** | Applied `0001_foundation_baseline` → `0002_core_auth_and_ingestion` (`alembic upgrade head`) over verified Session Pooler (`:5432`, `TLSv1.3`). Created `alembic_version` + all `5` application tables (`24` constraints, `16` indexes, `0` unexpected objects) in `public`; `table_grants` inherited for `postgres` only; `alembic check` clean (`No new upgrade operations detected.`); global Type ACL override intentionally skipped. |
| **Step 3 (Per-Table RLS & `ALL ROUTINES`)** | **PASS *(Executed 2026-12-13T06:36:57Z)*** | Executed defensive `REVOKE ALL ON ALL TABLES/SEQUENCES/ROUTINES IN SCHEMA public FROM PUBLIC, anon, authenticated, service_role` and `ENABLE ROW LEVEL SECURITY` on all `6` `public` tables (`alembic_version`, `users`, `user_roles`, `user_sessions`, `data_sources`, `data_import_jobs`). Verified `relrowsecurity = true`, `relforcerowsecurity = false`, `0` policies, `postgres`-only ownership & privileges preserved, `0002_core_auth_and_ingestion` intact, managed schemas untouched. |
| **Step 4 (Isolated Verification Probes)** | **PASS *(Executed 2026-12-13T06:39:16Z)*** | `16/16` isolated negative role probes (`authenticator`, `anon`, `authenticated`, `service_role` × `SELECT`/`INSERT` across `public` tables) failed with SQLSTATE `42501` (`permission denied`) and rolled back; catalog checks confirmed `PUBLIC`/`anon`/`authenticated`/`service_role`/`authenticator` hold `USAGE=False` and `any_table_crud=False`; rolled-back `postgres` `SELECT`/`INSERT`/`UPDATE`/`DELETE` succeeded cleanly (`0` persistent app rows); `alembic current` (`0002_core_auth_and_ingestion (head)`) & `alembic check` (`No new upgrade operations detected.`) passed; all `6` tables, `24` constraints, `16` indexes, RLS (`True`), `0` policies, and managed schemas verified intact. |

---

## 5. Stage 3B Step 1 Verification Log *(2026-12-13)*

- **Identity Precheck (`SET TRANSACTION READ ONLY`):** `current_database = postgres`, `current_user = postgres`, `PostgreSQL 17.12 on aarch64-unknown-linux-gnu`, `server_addr = 2406:da1c:10e4:6400:0:d9ec:2b61:c0d0/128`, `server_port = 5432`, `public_table_count = 0`.
- **`public` `nspacl` Before → After:**
  - Before: `{pg_database_owner=UC/pg_database_owner,=U/pg_database_owner,postgres=U/pg_database_owner,anon=U/pg_database_owner,authenticated=U/pg_database_owner,service_role=U/pg_database_owner}`
  - After: `{pg_database_owner=UC/pg_database_owner,postgres=UC/pg_database_owner}`
- **`has_schema_privilege(role, 'public', 'USAGE' / 'CREATE')` Before → After:**
  - `public`, `anon`, `authenticated`, `service_role`, `authenticator`: `(True, False)` → **`(False, False)`**
  - `postgres`: `(True, True)` → **`(True, True)`**
- **`pg_default_acl` (`postgres` in `public`) Before → After:**
  - `f` (Functions): `{postgres=X/postgres,anon=X/postgres,authenticated=X/postgres,service_role=X/postgres}` → **`{postgres=X/postgres}`**
  - `r` (Tables): `{postgres=arwdDxtm/postgres,anon=arwdDxtm/postgres,authenticated=arwdDxtm/postgres,service_role=arwdDxtm/postgres}` → **`{postgres=arwdDxtm/postgres}`**
  - `S` (Sequences): `{postgres=rwU/postgres,anon=rwU/postgres,authenticated=rwU/postgres,service_role=rwU/postgres}` → **`{postgres=rwU/postgres}`**
  - Statement `1F` (`REVOKE ALL ON TYPES FROM PUBLIC, anon, authenticated, service_role`) executed without error (`OK`).
- **Read-Only Post-Step-1 Catalog & `defaclobjtype = 'T'` Verification (`task-1016`, `SET TRANSACTION READ ONLY`):**
  - **Identity:** `host = aws-1-ap-southeast-2.pooler.supabase.com:5432`, `current_database = postgres`, `current_user = postgres`, `PostgreSQL 17.12 on aarch64-unknown-linux-gnu, compiled by gcc (GCC) 15.2.0, 64-bit`, `server_addr = 2406:da1c:10e4:6400:0:d9ec:2b61:c0d0/128`.
  - **Schema `public` (`pg_namespace`, `has_schema_privilege`):** `public_nspacl = {pg_database_owner=UC/pg_database_owner,postgres=UC/pg_database_owner}`; `postgres` has `USAGE=True, CREATE=True`; `public`, `anon`, `authenticated`, `service_role`, `authenticator` all have `USAGE=False, CREATE=False`.
  - **`pg_default_acl` (`postgres`, `public`) via `aclexplode`:** Only `'f'` (`EXECUTE` → `postgres`), `'r'` (`SELECT`/`INSERT`/`UPDATE`/`DELETE`/`TRUNCATE`/`REFERENCES`/`TRIGGER`/`MAINTAIN` → `postgres`), and `'S'` (`USAGE`/`SELECT`/`UPDATE` → `postgres`) exist; zero grants to `PUBLIC`, `anon`, `authenticated`, or `service_role` in `'f'`, `'r'`, or `'S'`.
  - **`defaclobjtype = 'T'` (Types) Finding (`GAP`):** Querying `pg_default_acl WHERE defaclobjtype = 'T'` returned **`0` rows (`[]`)**, and `SELECT acldefault('T', oid)` for `postgres` returned **`{=U/postgres,postgres=U/postgres}`** (PostgreSQL 17 built-in fallback grants `USAGE` to `PUBLIC` on new `TYPE`s when no `pg_default_acl` `'T'` override row exists).
  - **Risk Note & Gate:** Migrations `0001` and `0002` create zero custom PostgreSQL `TYPE`s, and `public` `USAGE=False` prevents Data API roles from resolving `public` objects.

---

## 6. Global Type Default ACL Investigation (`PostgreSQL 17.12`, `task-1035`)

Executed strictly read-only catalog inspection (`SET TRANSACTION READ ONLY`) on `postgres` (`oid = 16384`):

1. **Global `pg_default_acl` State (`defaclnamespace = 0 OR IS NULL`):**
   - `postgres` (`oid = 16384`): **`0` global rows** (`global_postgres_pg_default_acl = []`, `global_postgres_type_pg_default_acl = []`).
   - Database-wide global defaults (`all_global_pg_default_acl`): **`0` rows** across all roles.
   - `acldefault('T', 16384)`: **`{=U/postgres,postgres=U/postgres}`** — PostgreSQL 17's built-in hardwired default grants `USAGE` (`=U`) on newly created types to **`PUBLIC`** alongside owner `postgres`.
   - Existing `postgres`-owned non-system types (`pg_type` `typtype IN ('c', 'd', 'e', 'r')`): only `extensions.pg_stat_statements` and `extensions.pg_stat_statements_info` (`typacl = None`).

2. **Why Statement `1F` (`IN SCHEMA public REVOKE ALL ON TYPES`) Created No `pg_default_acl` Row:**
   - In PostgreSQL (`ALTER DEFAULT PRIVILEGES`), schema-scoped rules (`IN SCHEMA public`) are additive layers on top of global/built-in defaults and **cannot subtract** global or hardwired `=U` (`PUBLIC`) privileges unless a matching schema-scoped `pg_default_acl` row already exists.
   - Because Supabase only pre-populated `('postgres', 'public')` rows for `'f'`, `'r'`, and `'S'`—and had no `'T'` row—`IN SCHEMA public REVOKE ALL ON TYPES FROM PUBLIC, ...` had zero schema-scoped grants to subtract and exited `OK` as a no-op (`all_type_pg_default_acl = []`). To override built-in `=U/postgres`, PostgreSQL requires omitting `IN SCHEMA` (global scope).

3. **Impact Assessment of Proposed Global Override:**
   ```sql
   -- Not yet executed (evaluate before authorizing):
   ALTER DEFAULT PRIVILEGES
   FOR ROLE postgres
   REVOKE USAGE ON TYPES FROM PUBLIC;
   ```
   - **Future Types Scope:** Applies globally (`defaclnamespace = 0`) to **every future type created by `postgres` in any schema** (`CREATE TYPE`, domains, enums, composite/range types, and implicit row types of future `CREATE TABLE` statements). Does **not** affect types created by `supabase_admin`, `supabase_auth_admin`, or `supabase_storage_admin`.
   - **Existing Types:** **Unaffected** (`ALTER DEFAULT PRIVILEGES` never modifies existing `pg_type` objects).
   - **Supabase-Managed Schemas:** **No interference with `auth`, `storage`, `realtime`, or `vault`** (managed by Supabase's own internal admin roles, not `postgres`).
   - **Alembic `0001` & `0002` Compatibility:** **Zero interference** (`0001` is no-op; `0002` runs as `postgres` using built-in types + `CHECK` constraints, and `postgres` retains `U` on any implicit row type).
   - **Operational Risk:** Low under current `postgres`-only FastAPI runtime; **only** relevant later if a separate non-owner runtime role (e.g. Phase 12 `creatormitra_app`) is introduced alongside custom `CREATE TYPE`/`ENUM` objects, in which case explicit `GRANT USAGE ON TYPE` would be needed.

4. **Recommendation (`Necessary vs. Optional`):**
   - **Not strictly required for CreatorMitra's security model (`Optional Defense-in-Depth`):**
     1. `PUBLIC`, `anon`, `authenticated`, `service_role`, and `authenticator` already hold **`USAGE = False`** on `public` (`task-1016`), blocking object resolution inside `public`.
     2. Supabase Dashboard Data API is disabled by user (`CM-OPS-008`).
     3. `0001`, `0002`, and planned `0003` create no standalone custom PostgreSQL `TYPE`s.
   - **Decision Options:**
     - **Option 1 (Recommended — Proceed Directly):** Accept Step 1 (`public` schema + `f`/`r`/`S` locked) and authorize **Step 2 (`0001` & `0002`) → Step 3 (Per-Table RLS & `ALL ROUTINES` Lockdown) → Step 4 (Verification Probes)**.
     - **Option 2 (Strict Catalog Parity):** Authorize running global `ALTER DEFAULT PRIVILEGES FOR ROLE postgres REVOKE USAGE ON TYPES FROM PUBLIC;` first (reversible via `GRANT USAGE ON TYPES TO PUBLIC`), verify `defaclnamespace = 0, defaclobjtype = 'T'` = `{postgres=U/postgres}`, and then run Steps 2–4.

---

## 7. Stage 3B Step 2 Execution Log *(Alembic `0001` & `0002` — 2026-12-13T06:32Z / 12:02 IST)*

- **Authorization & Scope:** Executed **Step 2 ONLY** (`alembic upgrade head` for `0001_foundation_baseline` → `0002_core_auth_and_ingestion`). Global Type ACL override was intentionally skipped (`Option 1`). Migration `0003` does not exist and was not created; Step 3 (RLS lockdown) and Step 4 (verification probes) were intentionally deferred pending separate authorization.
- **Pre-Execution Identity & State Verification (`task-1051`, `SET TRANSACTION READ ONLY`):**
  - Endpoint: `aws-1-ap-southeast-2.pooler.supabase.com:5432` (`DATABASE_SSL_MODE=require`, client TLS `('TLSv1.3', ('TLS_AES_256_GCM_SHA384', 'TLSv1.3', 256))`)
  - Identity: `current_database = postgres`, `current_user = postgres`, `PostgreSQL 17.12 on aarch64-unknown-linux-gnu, compiled by gcc (GCC) 15.2.0, 64-bit`, `server_addr = 2406:da1c:10e4:6400:0:d9ec:2b61:c0d0/128`, `server_port = 5432`
  - Pre-migration state: `alembic_version` absent (`[]`), `public_table_count = 0`, managed schemas (`auth=27`, `realtime=3`, `storage=10`, `vault=1`)
  - Local migration directory check: only `0001_foundation_baseline.py` and `0002_core_auth_and_ingestion_foundation.py` present (`0002_core_auth_and_ingestion (head)`)
- **Command Execution (`task-1058`, completed `2026-12-13T06:32:29Z`, `exit code 0`):**
  - `alembic upgrade head`:
    - `Running upgrade  -> 0001_foundation_baseline, Foundation baseline migration (alembic_version initialization).`
    - `Running upgrade 0001_foundation_baseline -> 0002_core_auth_and_ingestion, Create core auth, session persistence, and initial ingestion foundation tables.`
  - `alembic current`: `0002_core_auth_and_ingestion (head)`
  - `alembic check`: `No new upgrade operations detected.`
- **Post-Execution Schema & Privilege Verification (`task-1068`, `SET TRANSACTION READ ONLY`):**
  - **Tables Created in `public` (`6`, all owned by `postgres`, `rowsecurity = False` awaiting Step 3):**
    1. `alembic_version` (`1` column: `version_num = '0002_core_auth_and_ingestion'`)
    2. `users` (`10` columns)
    3. `user_roles` (`4` columns)
    4. `user_sessions` (`10` columns)
    5. `data_sources` (`9` columns)
    6. `data_import_jobs` (`14` columns)
  - **Constraints & Indexes:** Verified all `24` constraints (`pk_*`, `fk_*`, `ck_*`, `uq_*`, `alembic_version_pkc`) and `16` indexes (`ix_*`, `pk_*`, `uq_*`, `alembic_version_pkc`) in `public`.
  - **Unexpected Objects Check:** `public_sequences = []`, `public_routines = []`, `public_custom_types = []`.
  - **Step 1 Default ACL Inheritance Confirmed (`role_table_grants`):** Every created `public` table grants `DELETE,INSERT,REFERENCES,SELECT,TRIGGER,TRUNCATE,UPDATE` **exclusively to `postgres`** (`0` grants to `PUBLIC`, `anon`, `authenticated`, or `service_role`).
  - **Managed Schemas Confirmed Untouched:** `auth` (`27`), `realtime` (`3`), `storage` (`10`), `vault` (`1`).
  - **Errors / Warnings:** Zero errors or warnings in live execution (`task-1058` / `task-1068` exited `0`). *(Initial sandboxed run hit expected `socket.gaierror` DNS block prior to network-enabled execution.)*
- **Step 2 Verdict:** **`PASS`** — Ready for **Step 3 (Per-Table `ENABLE ROW LEVEL SECURITY` + Defensive `REVOKE ALL ON ALL ...` Lockdown) → Step 4 (Isolated Verification Probes)** upon explicit authorization.

---

## 8. Stage 3B Step 3 Execution Log *(Per-Table RLS & Defensive `REVOKE` — 2026-12-13T06:36:57Z / 12:06 IST)*

- **Execution Timestamp:** `2026-12-13T06:36:57.818453+00:00` (`12:06:57 IST`, `task-1088`, `exit code 0`)
- **Database Identity Verified (`SET TRANSACTION READ ONLY`):**
  - Endpoint: `aws-1-ap-southeast-2.pooler.supabase.com:5432` (`DATABASE_SSL_MODE=require`, client TLS `('TLSv1.3', ('TLS_AES_256_GCM_SHA384', 'TLSv1.3', 256))`)
  - Identity: `current_database = postgres`, `current_user = postgres`, `PostgreSQL 17.12 on aarch64-unknown-linux-gnu, compiled by gcc (GCC) 15.2.0, 64-bit`, `server_addr = 2406:da1c:10e4:6400:0:d9ec:2b61:c0d0/128`, `server_port = 5432`
  - Precheck confirmed `alembic_version = '0002_core_auth_and_ingestion'`, exact `6` expected `public` tables, and Step 1 schema/default ACL invariants intact.
- **Exact SQL Statements Executed (Single Atomic Transaction as `postgres`):**
  1. `REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC, anon, authenticated, service_role;` (`OK`)
  2. `REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC, anon, authenticated, service_role;` (`OK`)
  3. `REVOKE ALL ON ALL ROUTINES IN SCHEMA public FROM PUBLIC, anon, authenticated, service_role;` (`OK`)
  4. `ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY;` (`OK`)
  5. `ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;` (`OK`)
  6. `ALTER TABLE public.user_roles ENABLE ROW LEVEL SECURITY;` (`OK`)
  7. `ALTER TABLE public.user_sessions ENABLE ROW LEVEL SECURITY;` (`OK`)
  8. `ALTER TABLE public.data_sources ENABLE ROW LEVEL SECURITY;` (`OK`)
  9. `ALTER TABLE public.data_import_jobs ENABLE ROW LEVEL SECURITY;` (`OK`)
- **RLS Status Per Table (Before → After) & Policies:**
  - `alembic_version`, `users`, `user_roles`, `user_sessions`, `data_sources`, `data_import_jobs`: `relrowsecurity`: `False` → **`True`** (`relforcerowsecurity = False`, `relowner = postgres`).
  - `pg_policies` in `public`: **`[]` (`0` permissive policies)** before and after.
- **Before / After Privilege Results:**
  - `has_schema_privilege` on `public`: `public`, `anon`, `authenticated`, `service_role`, `authenticator` remain `(False, False)`; `postgres` remains `(True, True)`.
  - `role_table_grants` in `public`: all `6` tables retain `DELETE,INSERT,REFERENCES,SELECT,TRIGGER,TRUNCATE,UPDATE` **exclusively for `postgres`** (`0` grants to `PUBLIC`, `anon`, `authenticated`, or `service_role`).
  - `role_usage_grants` (sequences) & `role_routine_grants` (routines) for `PUBLIC`/`anon`/`authenticated`/`service_role`: `[]` (`0` rows).
- **Schema & Managed Object Integrity:** `alembic_version = [('0002_core_auth_and_ingestion',)]`, `24` constraints intact, `16` indexes intact, managed schema counts unchanged (`auth=27`, `realtime=3`, `storage=10`, `vault=1`).
- **Errors / Warnings:** Zero errors or warnings in live execution (`task-1088` exited `0`). *(Initial sandboxed run hit expected `socket.gaierror` DNS block prior to network-enabled execution.)*
- **Step 3 Verdict:** **`PASS`** — Awaiting explicit authorization to run **Step 4 (Isolated Negative Role Probes & Rolled-Back `postgres` CRUD Verification)**.

---

## 9. Stage 3B Step 4 Execution Log *(Security & CRUD Verification — 2026-12-13T06:39:16Z / 12:09 IST)*

- **Test Execution Timestamp:** `2026-12-13T06:39:16.581185+00:00` (`12:09:16 IST`, `task-1105`, `exit code 0`; Alembic verification `task-1120` completed `2026-12-13T06:42:08Z`, `exit code 0`).
- **Database Identity Verified (`SET TRANSACTION READ ONLY`):**
  - Endpoint: `aws-1-ap-southeast-2.pooler.supabase.com:5432` (`DATABASE_SSL_MODE=require`, client TLS `('TLSv1.3', ('TLS_AES_256_GCM_SHA384', 'TLSv1.3', 256))`)
  - Identity: `current_database = postgres`, `current_user = postgres`, `PostgreSQL 17.12 on aarch64-unknown-linux-gnu, compiled by gcc (GCC) 15.2.0, 64-bit`, `server_addr = 2406:da1c:10e4:6400:0:d9ec:2b61:c0d0/128`, `server_port = 5432`
- **Catalog Privilege Matrix (`PUBLIC`, `anon`, `authenticated`, `service_role`, `authenticator`):**
  - `has_schema_privilege(..., 'public', 'USAGE')`: **`False`** for all `5` roles; `has_schema_privilege(..., 'public', 'CREATE')`: **`False`** for all `5` roles.
  - `has_table_privilege(..., 'public.<table>', 'SELECT, INSERT, UPDATE, DELETE')`: **`False`** across all `6` `public` tables for all `5` roles.
  - Sequences & routines in `public`: `0` sequences, `0` routines (`[]`).
- **Isolated Negative Role Probes (`16/16` Denied, SQLSTATE `42501`, All Rolled Back):**
  - Executed inside separate `conn.begin()` transactions with `SET LOCAL ROLE <role>` and immediate `rollback()`:
    - `authenticator` (`select_users`, `select_sessions`, `select_alembic`, `insert_data_sources`): **`4/4` DENIED** (`ProgrammingError`, `sqlstate=42501`)
    - `anon` (`select_users`, `select_sessions`, `select_alembic`, `insert_data_sources`): **`4/4` DENIED** (`ProgrammingError`, `sqlstate=42501`)
    - `authenticated` (`select_users`, `select_sessions`, `select_alembic`, `insert_data_sources`): **`4/4` DENIED** (`ProgrammingError`, `sqlstate=42501`)
    - `service_role` (`select_users`, `select_sessions`, `select_alembic`, `insert_data_sources`): **`4/4` DENIED** (`ProgrammingError`, `sqlstate=42501` — confirms privilege revocation blocks `service_role` even with `rolbypassrls=true`)
- **`postgres` Positive CRUD & Rollback Confirmation:**
  - Pre-CRUD counts: `alembic_version = 1`, all `5` application tables (`users`, `user_roles`, `user_sessions`, `data_sources`, `data_import_jobs`) = `0`.
  - Temporary `INSERT` into `public.data_sources` + `SELECT` verified `('Step4 Smoke Probe', 'pending')`.
  - `UPDATE` + `SELECT` verified `('Step4 Smoke Probe', 'verified')`.
  - `DELETE` + `SELECT COUNT(*)` verified `0`.
  - Executed `await tx.rollback()` (`crud_transaction_rolled_back = True`); post-rollback `SET TRANSACTION READ ONLY` count check confirmed `0` rows persisted across all `5` application tables (`alembic_version = 1`).
- **Alembic Post-Lockdown Verification (`task-1120`):**
  - `alembic current`: `0002_core_auth_and_ingestion (head)`
  - `alembic check`: `No new upgrade operations detected.`
- **Final Integrity Checks (`FINAL_INTEGRITY`):**
  - All `6` expected `public` tables intact with `relrowsecurity = True` and `relforcerowsecurity = False`.
  - `pg_policies` in `public`: **`[]` (`0` policies)**.
  - Constraints (`24`) and indexes (`16`) intact; `public_sequences = []`, `public_routines = []`; `table_grant_grantees = ['postgres']`; `public_nspacl = {pg_database_owner=UC/pg_database_owner,postgres=UC/pg_database_owner}`.
  - Managed schemas unmodified: `auth` (`27`), `realtime` (`3`), `storage` (`10`), `vault` (`1`).
- **Errors / Warnings:** Zero errors or warnings in live execution (`task-1105` / `task-1120` exited `0`). *(Initial sandboxed commands hit expected `socket.gaierror` DNS restriction prior to network-enabled execution.)*
- **Step 4 Verdict:** **`PASS`** — Stage 3B Supabase Baseline Migrations & Security Lockdown complete. Stopped here pending further authorization before `Phase 3-AUTH` implementation (`migration 0003` + Instagram Login endpoints).
