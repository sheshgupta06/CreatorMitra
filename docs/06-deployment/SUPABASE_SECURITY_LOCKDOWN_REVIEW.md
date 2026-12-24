# CreatorMitra — Independent Technical Review of Supabase Security Lockdown Plan

**Document ID:** `CM-OPS-006`  
**Stage:** Stage 3A.2 Technical Review *(Strictly Read-Only)*  
**Subject Reviewed:** [`SUPABASE_SECURITY_LOCKDOWN_PLAN.md`](./SUPABASE_SECURITY_LOCKDOWN_PLAN.md) (`CM-OPS-005`)  
**Evidence Baseline:** [`SUPABASE_PRE_MIGRATION_SECURITY_AUDIT.md`](./SUPABASE_PRE_MIGRATION_SECURITY_AUDIT.md) (`CM-OPS-004`), PostgreSQL `17.12` catalog inspection (`pg_roles`, `pg_auth_members`, `pg_namespace`, `pg_default_acl`), [`0001_foundation_baseline.py`](../../backend/migrations/versions/0001_foundation_baseline.py), [`0002_core_auth_and_ingestion_foundation.py`](../../backend/migrations/versions/0002_core_auth_and_ingestion_foundation.py)  
**Review Posture:** **Strictly Read-Only** — zero SQL executed, zero grants/RLS modified, zero Dashboard settings changed, zero migrations run.

---

## 1. Review Verdict

### **GO / NO-GO Recommendation: CONDITIONAL GO (Approve Execution After Applying Critical/High Corrections Below)**

The proposed hardening architecture in [`SUPABASE_SECURITY_LOCKDOWN_PLAN.md`](./SUPABASE_SECURITY_LOCKDOWN_PLAN.md) is **technically sound at its core**: revoking `PUBLIC`/`anon`/`authenticated`/`service_role` on `public`, locking `ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public`, enabling default-deny RLS without `FORCE`, and keeping `postgres` (`pg_database_owner` + `rolbypassrls = true`) untouched preserves full FastAPI and Alembic functionality while closing the observed `arwdDxtm` default-privilege exposure.

However, this review identified **1 Critical**, **2 High**, **2 Medium**, and **2 Low** findings—most notably an **unsafe Step 4 Rollback block that would disable RLS and grant full table privileges to Data API roles**, and **suboptimal ordering** that delays disabling the Dashboard Data API until after migrations run. Applying the exact SQL and order corrections in Section 4 resolves all blockers.

---

## 2. Verification Against All 10 Technical Criteria + Managed Schema Safety

| # | Audit Question | Verdict | Technical Verification Basis |
| :--- | :--- | :--- | :--- |
| **1** | **Every `REVOKE` valid for executing role (`postgres`)?** | **Partial Pass *(See `REV-03`)*** | `postgres` inherits `pg_database_owner` (owner of `public`), so Step 1 (`SCHEMA public`, `FOR ROLE postgres`) and Step 4 (tables/sequences/functions created by `postgres`) are valid. **Exception:** Step 2 (`FOR ROLE supabase_admin`) **fails** if run as `postgres` (`rolsuper = false`, not a member of `supabase_admin`). |
| **2** | **`postgres` retains schema, table, sequence, and migration privileges?** | **PASS** | `postgres` keeps both inherited (`pg_database_owner=UC`) and explicit (`postgres=UC`) `USAGE` + `CREATE` on `public`, owns every Alembic table/sequence, and holds `rolbypassrls = true`. |
| **3** | **Default privileges correctly revoked for future objects?** | **PASS *(With `REV-05` refinement)*** | `ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public` strips `anon`, `authenticated`, and `service_role` from future tables, sequences, and functions. Adding `REVOKE ALL ON TYPES` (`REV-05`) also protects future custom enums/domains from PostgreSQL's built-in `PUBLIC` `USAGE` default. |
| **4** | **Could global default privileges still grant access?** | **Verified Safe for `public` *(Caveat `REV-07`)*** | Stage 3A.1 `pg_default_acl` returned **zero** `<GLOBAL>` (`defaclnamespace = 0`) entries. PostgreSQL built-in defaults grant nothing on tables/sequences to `PUBLIC`, while functions/types default to `PUBLIC` unless a schema-scoped `pg_default_acl` row keeps `PUBLIC` excluded (`{postgres=X/postgres}`). |
| **5** | **`supabase_admin` operations executable by available role?** | **NO (`REV-03`)** | Confirmed via `pg_roles` (`postgres.rolsuper = false`) and `pg_auth_members`: `postgres` cannot `SET ROLE supabase_admin` or alter `supabase_admin`'s `pg_default_acl`. Must be excluded from `postgres` scripts. |
| **6** | **`anon`, `authenticated`, and `service_role` blocked via PostgREST?** | **PASS** | Removing `PUBLIC` (`=U`), `anon`, `authenticated`, and `service_role` `USAGE` on `public` + default/table `REVOKE ALL` blocks PostgREST (`authenticator`) at both schema resolution and object ACL checks—**including `service_role` despite `rolbypassrls = true`**. |
| **7** | **RLS without permissive policies provides default-deny?** | **PASS** | In PostgreSQL, enabling RLS (`ENABLE ROW LEVEL SECURITY`) with zero permissive policies denies 100% of rows to `anon`/`authenticated` (`service_role` bypasses RLS via `rolbypassrls = true`, which is blocked at the `REVOKE` + Dashboard layers instead). |
| **8** | **Alembic `upgrade`, `inspect`/`check`, and `downgrade` work?** | **PASS *(With `REV-04` caveat)*** | `postgres` can `upgrade`, `check` (Alembic ignores RLS/ACL state), and `downgrade`. Caveat: `downgrade 0001` followed by `upgrade head` recreates `0002` tables with `relrowsecurity = false` unless Step 4 is re-applied. |
| **9** | **Rollback restores only intended privileges without exposing data?** | **FAIL (`REV-01`)** | Step 4 Rollback disables RLS **and** grants `ALL PRIVILEGES` on all `public` tables to `anon`, `authenticated`, and `service_role`. If executed after `0002` holds user data while Data API is active, it immediately exposes application tables. |
| **10** | **Dashboard Data API hardening before or after migrations?** | **Before Migrations (`REV-02`)** | Disabling Data API (or removing `public`/`graphql_public` from Exposed schemas) **before** `0001`/`0002` closes the transient window between `0002` table creation (`pgrst_ddl_watch`) and Step 4 RLS lockdown. |
| **+1** | **Supabase-managed schemas/objects untouched?** | **PASS** | All proposed SQL targets `SCHEMA public`, `FOR ROLE postgres IN SCHEMA public`, or the 6 explicit `public.*` tables (`alembic_version`, `users`, `user_roles`, `user_sessions`, `data_sources`, `data_import_jobs`). `auth`, `storage`, `realtime`, `vault`, `extensions`, `graphql`, `graphql_public`, and `pgbouncer` are completely untouched. |

---

## 3. Classified Findings

| ID | Severity | Finding | Technical Impact | Required Resolution |
| :--- | :--- | :--- | :--- | :--- |
| **`REV-01`** | **Critical** | **Step 4 Rollback Blindly Exposes Application Tables** | Rollback Step 4 executes `ALTER TABLE ... DISABLE ROW LEVEL SECURITY` followed by `GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO anon, authenticated, service_role` and `GRANT USAGE ON SCHEMA public TO PUBLIC...`. Running this after `users`, `user_sessions`, or future `oauth_tokens` contain real rows exposes full table CRUD to Data API keys. | Replace Step 4 Rollback with two safe paths: **(A)** pre-data/empty-schema rollback only after `alembic downgrade base`, or **(B)** RLS-first Data API transition (never grant `ALL` without explicit per-user RLS policies and never grant to `anon`/`service_role` in app rollback). |
| **`REV-02`** | **High** | **Dashboard Data API Disable Ordered After Migrations** | Running Section 7 Dashboard Data API disable *after* Step 3 (`0002`) & Step 4 creates a transient interval where `pgrst_ddl_watch` notifies PostgREST of newly created `public` tables (`users`, `user_sessions`) before RLS is enabled. | Move Dashboard **Disable Data API / Remove `public` & `graphql_public` from Exposed Schemas** to **Pre-Migration (Step 0)** before running `0001`/`0002`. |
| **`REV-03`** | **High** | **Step 2 (`FOR ROLE supabase_admin`) Unexecutable by `postgres`** | Stage 3A.1 proved `postgres` has `rolsuper = false` and holds no membership in `supabase_admin`. Including Step 2 in a `postgres` SQL script aborts with `permission denied` / `must be able to SET ROLE "supabase_admin"`. | Exclude Step 2 from automated `postgres` execution; run only Steps 1 & 4 as `postgres` (all CreatorMitra Alembic tables are created by `postgres`, and Step 4A defensively revokes grants on any object in `public` owned by `postgres`). |
| **`REV-04`** | **Medium** | **Alembic `downgrade` + Re-`upgrade` Resets Table RLS to `false`** | Step 4 enables RLS outside `0002`. Dropping and recreating `0002` tables resets `relrowsecurity = false` while `pg_default_acl` remains locked (`0` grants to Data API roles). | Re-run Step 4 after any `downgrade`/`upgrade` cycle on `0002`, and require every future migration (`0003`+) to embed `op.execute("ALTER TABLE public.<table> ENABLE ROW LEVEL SECURITY")` directly in `upgrade()`. |
| **`REV-05`** | **Medium** | **Step 1/4 Miss `TYPES` Default ACL & Use `FUNCTIONS` Instead of `ROUTINES`** | In PostgreSQL 17, custom `CREATE TYPE`/`ENUM` defaults to `USAGE` for `PUBLIC` unless overridden by `ALTER DEFAULT PRIVILEGES ... REVOKE ALL ON TYPES FROM PUBLIC`, and `ALL FUNCTIONS` excludes `PROCEDURE`s unlike `ALL ROUTINES`. | Add `REVOKE ALL ON TYPES` in Step 1 and change `ALL FUNCTIONS IN SCHEMA public` to `ALL ROUTINES IN SCHEMA public` in Step 4A. |
| **`REV-06`** | **Low** | **Negative `SET LOCAL ROLE` Probes Abort Single-Connection Scripts** | When `SELECT id FROM public.users LIMIT 1` fails with `permission denied` (`42501`), PostgreSQL enters aborted-transaction state (`25P02`) until `ROLLBACK` runs. | Execute each role-denial check inside an isolated `try / except InsufficientPrivilegeError` + explicit `ROLLBACK` block (never batch all 3 probes into one raw multi-statement call). |
| **`REV-07`** | **Low** | **Verify Function `PUBLIC` Exclusion Remains Explicit in `pg_default_acl`** | After Step 1E strips `anon`/`authenticated`/`service_role` from `postgres` functions `pg_default_acl`, PostgreSQL retains `{postgres=X/postgres}` rather than deleting the row, keeping `=X` (`PUBLIC`) disabled—this should be explicitly asserted post-Step 1. | Assert `defaclacl::text` contains no `=X/` (`PUBLIC`) entry for `postgres` `public` functions (`b'f'`) during Section 5 verification. |

---

## 4. Corrected SQL & Exact Execution Order

### Step 0 — Manual Supabase Dashboard Lockdown *(Run FIRST, Before Any SQL or Migration)*
1. In **Supabase Dashboard → Project Settings → Data API**: **Disable Data API** (or remove `public` and `graphql_public` from **Exposed schemas**).
2. Confirm Supabase Auth remains unconfigured (`AD-012`).

---

### Step 1 — Corrected Pre-Migration Schema & Default ACL Lockdown *(Run as `postgres` BEFORE `0001`/`0002`)*

```sql
BEGIN;

-- 1A. Revoke public schema USAGE/CREATE from PUBLIC and Supabase Data API roles
REVOKE ALL ON SCHEMA public FROM PUBLIC, anon, authenticated, service_role;

-- 1B. Preserve direct + inherited (pg_database_owner) USAGE & CREATE for postgres
GRANT USAGE, CREATE ON SCHEMA public TO postgres;

-- 1C. Lock future postgres-created TABLES, SEQUENCES, ROUTINES/FUNCTIONS, and TYPES in public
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
*(Note: Step 2 for `FOR ROLE supabase_admin` is intentionally omitted from `postgres` execution per `REV-03`.)*

---

### Step 2 — Stage 3B Alembic Migrations *(Run as `postgres`, Session Pooler `:5432` or Direct `:5432`)*
- Execute `alembic upgrade head` (`0001_foundation_baseline` → `0002_core_auth_and_ingestion`), then run `alembic current` and `alembic check`.

---

### Step 3 — Corrected Post-`0002` RLS & Defense-in-Depth Lockdown *(Run as `postgres` IMMEDIATELY AFTER Step 2)*

```sql
BEGIN;

-- 3A. Defensive REVOKE across all tables, sequences, and routines (functions + procedures) in public
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON ALL ROUTINES IN SCHEMA public FROM PUBLIC, anon, authenticated, service_role;

-- 3B. Enable fail-closed RLS (zero permissive policies for anon/authenticated; no FORCE needed)
ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.data_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.data_import_jobs ENABLE ROW LEVEL SECURITY;

COMMIT;
```

---

### Step 4 — Post-Lockdown Verification *(Run as `postgres`)*
Run the Section 5 verification queries from [`SUPABASE_SECURITY_LOCKDOWN_PLAN.md`](./SUPABASE_SECURITY_LOCKDOWN_PLAN.md), enforcing two review refinements:
1. Assert `pg_default_acl` (`postgres` in `public`) contains zero `anon`, `authenticated`, `service_role`, or `PUBLIC` (`=`) entries across `r`, `S`, `f`, and `T` (`REV-07`).
2. Run each `SET LOCAL ROLE anon` / `authenticated` / `service_role` probe inside its own isolated transaction with explicit `ROLLBACK` upon `permission denied` (`REV-06`), followed by the rolled-back `postgres` `INSERT/SELECT/ROLLBACK` probe and `alembic check`.

---

## 5. Role-Specific Execution Requirements

| Execution Role | Permitted Steps | Prohibited / Failing Operations |
| :--- | :--- | :--- |
| **Supabase Project Owner / Admin (Dashboard UI)** | Step 0 (disable Data API / unexpose `public` & `graphql_public`), check Security Advisor | Do not create Supabase Auth triggers in `public` |
| **`postgres` (Verified Session Pooler / Direct DSN)** | Step 1 (`SCHEMA public` + `FOR ROLE postgres` default ACLs), Step 2 (`alembic upgrade head`), Step 3 (`REVOKE ALL ON ALL ...` + `ENABLE ROW LEVEL SECURITY`), Step 4 (verification) | Cannot run `ALTER DEFAULT PRIVILEGES FOR ROLE supabase_admin` (`REV-03`: `rolsuper = false`) |
| **`supabase_admin` (Platform Internal Superuser Only)** | Not required for CreatorMitra; only needed if ever revoking `supabase_admin`'s own `pg_default_acl` | Not accessible over CreatorMitra's `postgres` DSN |

---

## 6. Rollback Risks & Corrected Safe Rollback Strategy

### Why Original Rollback Step 4 Is Unsafe (`REV-01`)
Disabling RLS while simultaneously running `GRANT ALL PRIVILEGES ON ALL TABLES ... TO anon, authenticated, service_role` and `GRANT USAGE ON SCHEMA public TO PUBLIC, anon, authenticated, service_role` immediately grants unauthenticated (`anon`) and privileged (`service_role`) full read/write/truncate access to `public.users`, `public.user_sessions`, and `public.data_import_jobs` if Data API is enabled.

### Safe Rollback Paths

1. **Rollback If Still Pre-Data / Empty Application Tables (First Execute `alembic downgrade base`):**
   Only after dropping application tables (`users`, `user_sessions`, etc.) or confirming `0` user rows exist—and while Data API remains disabled—run Step 1 default-ACL rollback:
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
2. **Rollback If Live Data Exists in `public` (Zero Blanket `DISABLE ROW LEVEL SECURITY` / `GRANT ALL`):**
   - **Never** disable RLS or grant `ALL` to `anon`/`service_role` on populated CreatorMitra tables.
   - If a specific future table must ever be exposed selectively via PostgREST, first author and verify narrow row-level `CREATE POLICY ... FOR SELECT TO authenticated USING (...)` policies **while RLS stays enabled**, and grant only the minimum required column/verb (`SELECT`) to `authenticated`—never blanket `ALL` to `PUBLIC` or `anon`.

---

## 7. Final Recommendation

- **CONDITIONAL GO:** Authorize execution **only** using the corrected order in Section 4 (**Step 0 Dashboard Data API Lock → Step 1 Corrected `postgres` Lockdown → Stage 3B `0001`/`0002` Migrations → Step 3 RLS + `ALL ROUTINES` Lockdown → Step 4 Isolated Verification Probes**) and replacing the original unsafe Step 4 Rollback with Section 6's safe rollback rules.
- **No Changes Executed:** No SQL, grant/RLS modifications, Dashboard updates, or migrations were executed during this review.
