# CreatorMitra — Finalized PostgreSQL Security Lockdown Plan

**Document ID:** `CM-OPS-005` *(Finalized per `CM-OPS-006`)*  
**Stage:** Stage 3A.2 — Execution-Ready Security Hardening Plan *(Awaiting Authorization)*  
**Primary References:** [`SUPABASE_PRE_MIGRATION_SECURITY_AUDIT.md`](./SUPABASE_PRE_MIGRATION_SECURITY_AUDIT.md) (`CM-OPS-004`), [`SUPABASE_SECURITY_LOCKDOWN_REVIEW.md`](./SUPABASE_SECURITY_LOCKDOWN_REVIEW.md) (`CM-OPS-006`), [`SUPABASE_SECURITY_LOCKDOWN_FINAL_PLAN.md`](./SUPABASE_SECURITY_LOCKDOWN_FINAL_PLAN.md) (`CM-OPS-007`), [`DECISIONS.md`](../03-architecture/DECISIONS.md) (`AD-011`, `AD-012`)  
**Target Database:** Supabase Managed PostgreSQL `17.12` (`aws-1-ap-southeast-2`, Session Pooler `:5432`)  
**Scope Notice:** **Documentation only.** Zero SQL, zero Dashboard changes, and zero migrations have been executed.

---

## 1. Prerequisites & Role Boundaries

### Prerequisites Before Execution
1. Verified Supabase Session Pooler connection (`STAGE 2 PASS`: `DATABASE_SSL_MODE=require`, `DATABASE_USE_TRANSACTION_POOLER=false`, `TLSv1.3`).
2. Confirmed empty `public` schema (`STAGE 3A PASS`: `0` tables, `0` `alembic_version`).
3. **Mandatory Step 0 Gate:** Supabase Data API disabled (or `public` and `graphql_public` removed from Exposed schemas) and verified prior to running Step 2 migrations (`REV-02`).

### Role Execution Boundaries (`REV-03`)
- **`postgres` Role (CreatorMitra DSN):** `rolsuper = false`, `rolbypassrls = true`, member of `pg_database_owner`, `anon`, `authenticated`, `service_role`. Executes **Steps 1, 2, 3, and 4**.
- **`supabase_admin` Boundary:** `postgres` is **not** a superuser and **not** a member of `supabase_admin`. Therefore, `ALTER DEFAULT PRIVILEGES FOR ROLE supabase_admin` is **excluded** from automated `postgres` execution (`REV-03`). All CreatorMitra DDL runs strictly as `postgres`, and Step 0 + Step 3 defensive `REVOKE ALL ON ALL ... IN SCHEMA public` protect `public` cleanly.
- **Managed Schemas Untouched:** Zero statements target `auth`, `storage`, `realtime`, `vault`, `extensions`, `graphql`, `graphql_public`, or `pgbouncer`.

---

## 2. Execution Sequence (Exact Order)

### Step 0 — Supabase Dashboard Data API Lockdown *(Prerequisite — Manual Admin Action)*
1. Open **Supabase Dashboard → Project Settings → Data API** (or **API Settings**).
2. **Disable the Data API** (or remove `public` and `graphql_public` from **Exposed schemas**).
3. Leave Supabase Auth providers unconfigured (`AD-012`).
4. **Gate Check (`REV-02`):** Confirm the Dashboard displays Data API disabled / `public` removed from Exposed schemas before starting Step 1 or Step 2. *(Stop if `public` remains exposed.)*

---

### Step 1 — PostgreSQL Schema & Default ACL Lockdown *(Execute as `postgres`, BEFORE Migrations)*

```sql
BEGIN;

-- 1A. Revoke public schema USAGE/CREATE from PUBLIC and Supabase Data API roles
REVOKE ALL ON SCHEMA public FROM PUBLIC, anon, authenticated, service_role;

-- 1B. Explicitly grant USAGE & CREATE to FastAPI/Alembic role (postgres)
GRANT USAGE, CREATE ON SCHEMA public TO postgres;

-- 1C. Lock future postgres-created TABLES, SEQUENCES, FUNCTIONS, and TYPES in public
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    REVOKE ALL ON TABLES FROM PUBLIC, anon, authenticated, service_role;

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    REVOKE ALL ON SEQUENCES FROM PUBLIC, anon, authenticated, service_role;

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    REVOKE ALL ON FUNCTIONS FROM PUBLIC, anon, authenticated, service_role;

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    REVOKE ALL ON TYPES FROM PUBLIC, anon, authenticated, service_role;

COMMIT;
```

- **PostgreSQL 17 Notes (`REV-05`):** In `ALTER DEFAULT PRIVILEGES`, `FUNCTIONS` and `TYPES` prevent future `postgres`-owned functions and custom enum/domain types from inheriting PostgreSQL's built-in `PUBLIC` `EXECUTE`/`USAGE` grants, while `TABLES` and `SEQUENCES` block `anon`, `authenticated`, and `service_role`.

---

### Step 2 — Alembic Migrations `0001` & `0002` *(Execute as `postgres`, AFTER Step 0 & Step 1)*

Run inside `backend/` with `backend/.env` pointing to Supabase (`DATABASE_SSL_MODE=require`, `:5432`):
1. `alembic upgrade head` (applies `0001_foundation_baseline` → `0002_core_auth_and_ingestion`, creating `alembic_version`, `users`, `user_roles`, `user_sessions`, `data_sources`, and `data_import_jobs` owned by `postgres`).
2. `alembic current` (must show `0002_core_auth_and_ingestion (head)`).
3. `alembic check` (must report `No new upgrade operations detected.`).

#### Downgrade/Upgrade Safety Mandate (`REV-04`)
- Step 3 below enables RLS out-of-band for `0002` tables. Any future `alembic downgrade 0001_foundation_baseline` followed by `alembic upgrade head` will recreate `0002` tables with `relrowsecurity = false`; **Step 3 MUST be re-executed immediately after any `0002` downgrade/upgrade cycle**.
- **All future application table migrations (`0003_instagram_exclusive_auth` and Phases 4–9)** MUST embed `op.execute("ALTER TABLE public.<table> ENABLE ROW LEVEL SECURITY")` directly inside `upgrade()` so newly created tables never lack RLS across migration cycles.

---

### Step 3 — Application Table RLS & Permission Lockdown *(Execute as `postgres`, IMMEDIATELY AFTER Step 2)*

```sql
BEGIN;

-- 3A. Defensive REVOKE across all tables, sequences, and routines (functions + procedures) in public
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON ALL ROUTINES IN SCHEMA public FROM PUBLIC, anon, authenticated, service_role;

-- 3B. Enable fail-closed Row-Level Security (zero permissive policies for anon/authenticated)
--     FORCE ROW LEVEL SECURITY is intentionally omitted (postgres and service_role hold rolbypassrls=true;
--     service_role is blocked by Step 1 + Step 3A REVOKEs and Step 0 Data API lockdown)
ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.data_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.data_import_jobs ENABLE ROW LEVEL SECURITY;

COMMIT;
```

---

### Step 4 — Isolated Security & Database Functionality Verification *(Execute as `postgres`)*

#### 4.1 Read-Only Catalog & Privilege Checks

| Check | Exact SQL | Expected Result |
| :--- | :--- | :--- |
| **Schema Privileges** | `SELECT r AS role_name, has_schema_privilege(r, 'public', 'USAGE') AS can_usage, has_schema_privilege(r, 'public', 'CREATE') AS can_create FROM unnest(ARRAY['public', 'anon', 'authenticated', 'service_role', 'authenticator', 'postgres']) AS r;` | `postgres`: `(True, True)`. All 5 other roles (`public`, `anon`, `authenticated`, `service_role`, `authenticator`): `(False, False)`. |
| **Default ACLs (`postgres` in `public`)** | `SELECT pg_get_userbyid(d.defaclrole) AS def_role, n.nspname AS schema_name, d.defaclobjtype, d.defaclacl::text FROM pg_default_acl d JOIN pg_namespace n ON n.oid = d.defaclnamespace WHERE n.nspname = 'public' AND pg_get_userbyid(d.defaclrole) = 'postgres' ORDER BY 3;` | Rows for `b'r'`, `b'S'`, `b'f'`, and `b'T'` contain **zero** `anon`, `authenticated`, `service_role`, or `=` (`PUBLIC`) grants (verified `REV-07`: no `=X/` on `b'f'`). |
| **Table Grants** | `SELECT grantee, table_name, privilege_type FROM information_schema.role_table_grants WHERE table_schema = 'public' ORDER BY table_name, grantee, privilege_type;` | `grantee` is `postgres` only across all 6 tables (`0` rows for `PUBLIC`, `anon`, `authenticated`, `service_role`). |
| **Sequence Grants** | `SELECT grantee, object_name, privilege_type FROM information_schema.role_usage_grants WHERE object_schema = 'public' ORDER BY object_name, grantee;` | `0` rows for `PUBLIC`, `anon`, `authenticated`, `service_role`. |
| **Routine (`FUNCTION`/`PROCEDURE`) Grants** | `SELECT grantee, routine_name, privilege_type FROM information_schema.role_routine_grants WHERE routine_schema = 'public' AND grantee IN ('PUBLIC', 'anon', 'authenticated', 'service_role');` | `0` rows returned. |
| **RLS Status & Policies** | `SELECT c.relname AS table_name, c.relrowsecurity AS rls_enabled, c.relforcerowsecurity AS rls_forced FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') ORDER BY 1;` and `SELECT tablename, policyname FROM pg_policies WHERE schemaname = 'public';` | All 6 tables (`alembic_version`, `data_import_jobs`, `data_sources`, `user_roles`, `user_sessions`, `users`) show `rls_enabled = True`, `rls_forced = False`; `pg_policies` returns `0` rows. |

#### 4.2 Isolated Negative Role Probes (`REV-06`)
Run each probe in its **own** isolated transaction (`try / except InsufficientPrivilegeError` followed by `ROLLBACK`):
- **Probe A (`anon`):** `BEGIN; SET LOCAL ROLE anon; SELECT id FROM public.users LIMIT 1;` → **Expected:** Fails with SQLSTATE `42501` (`InsufficientPrivilegeError` — permission denied for schema `public` or table `users`), then `ROLLBACK;`.
- **Probe B (`authenticated`):** `BEGIN; SET LOCAL ROLE authenticated; SELECT id FROM public.users LIMIT 1;` → **Expected:** Fails with SQLSTATE `42501`, then `ROLLBACK;`.
- **Probe C (`service_role`):** `BEGIN; SET LOCAL ROLE service_role; SELECT id FROM public.users LIMIT 1;` → **Expected:** Fails with SQLSTATE `42501` (verifies privilege denial even with `rolbypassrls = true`), then `ROLLBACK;`.

#### 4.3 FastAPI (`postgres`) Functionality & Alembic Probe
- **Rolled-Back CRUD Smoke Test (`postgres`):**
  ```sql
  BEGIN;
  INSERT INTO public.data_sources (id, name, source_type, license_reference, audit_status, created_at, updated_at)
  VALUES ('00000000-0000-4000-8000-000000000001', 'Lockdown Smoke Probe', 'user_upload', 'smoke_test', 'pending', NOW(), NOW());
  SELECT name, audit_status FROM public.data_sources WHERE id = '00000000-0000-4000-8000-000000000001';
  ROLLBACK;
  ```
  **Expected:** Returns `('Lockdown Smoke Probe', 'pending')`, then rolls back leaving `0` rows persisted.
- **Alembic Post-Hardening Check:** `alembic check` returns `No new upgrade operations detected.` (`exit code 0`).

---

## 3. Stop Conditions (Halt Immediately If Triggered)

Abort execution and do not proceed to application usage if any condition occurs:
1. **Step 0 Unverified:** Supabase Data API remains enabled with `public` in Exposed schemas.
2. **Unexpected Existing Objects:** Step 1 discovers unowned tables or unexpected rows in `public` before `0001` runs.
3. **Any Verification Failure in Step 4:**
   - Any of `public`, `anon`, `authenticated`, `service_role`, or `authenticator` shows `can_usage = True` on `public` or any grant in `role_table_grants` / `role_usage_grants` / `role_routine_grants`.
   - Any `pg_default_acl` entry for `postgres` in `public` retains `anon`, `authenticated`, `service_role`, or `=` (`PUBLIC`).
   - Any of the 6 `public` tables reports `rls_enabled = False`.
   - Any negative probe (`anon`, `authenticated`, `service_role`) **succeeds** instead of raising `permission denied`.
   - `postgres` CRUD rollback probe or `alembic check` fails.

---

## 4. Safe Rollback Instructions (`REV-01`)

> **CRITICAL SAFETY RULE:** **NEVER** execute `ALTER TABLE ... DISABLE ROW LEVEL SECURITY` paired with `GRANT ALL PRIVILEGES ... TO anon, authenticated, service_role` on populated application tables (`users`, `user_sessions`, `data_import_jobs`). Doing so exposes live application data to Supabase Data API keys.

### Scenario A — Emergency Pre-Data Rollback (Empty Schema Only, After Controlled `alembic downgrade base`)
**Irreversible / Data-Loss Risk Warning:** Running `alembic downgrade base` **drops all CreatorMitra tables and permanently deletes all data in them**. Execute Scenario A **only** on an empty/pre-launch database or after taking a verified `pg_dump` / Supabase snapshot, while Step 0 Data API remains disabled:

1. Verify `public` tables contain zero production rows (or back up first).
2. Run `alembic downgrade base` (drops `data_import_jobs`, `data_sources`, `user_sessions`, `user_roles`, `users`, and `alembic_version`).
3. Verify `SELECT COUNT(*) FROM pg_tables WHERE schemaname = 'public'` returns **`0`**.
4. Only after confirming `0` tables remain in `public`, restore schema and default ACL defaults if needed:
   ```sql
   BEGIN;
   GRANT USAGE ON SCHEMA public TO PUBLIC, anon, authenticated, service_role;

   ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
       GRANT ALL PRIVILEGES ON TABLES TO anon, authenticated, service_role;

   ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
       GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO anon, authenticated, service_role;

   ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
       GRANT EXECUTE ON FUNCTIONS TO anon, authenticated, service_role;

   ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
       GRANT USAGE ON TYPES TO PUBLIC;
   COMMIT;
   ```

### Scenario B — Live Database (If Populated Data Exists)
- Keep `ENABLE ROW LEVEL SECURITY` **enabled** on every table.
- Do **not** restore `PUBLIC` / `anon` / `service_role` `ALL` privileges. If selective PostgREST access were ever adopted in a future architecture decision, write and test explicit row-level `CREATE POLICY` rules *first* while RLS remains enabled, and grant only the minimum required table verbs (`SELECT`) to `authenticated`.
