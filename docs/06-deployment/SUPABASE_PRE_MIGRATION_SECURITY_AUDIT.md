# CreatorMitra — Stage 3A.1 Supabase Pre-Migration Security Audit

**Document ID:** `CM-OPS-004`  
**Audit Stage:** Stage 3A.1 — Strictly Read-Only Data API & Privilege Security Audit  
**Database Audited:** Supabase Managed PostgreSQL `17.12` (`aws-1-ap-southeast-2.pooler.supabase.com:5432`)  
**Connection Path:** Verified Session Pooler over `TLSv1.3` (`DATABASE_SSL_MODE=require`, `postgres` role)  
**Audit Posture:** **Strictly Read-Only** (`SET TRANSACTION READ ONLY`) — zero DDL, DML, grant changes, RLS edits, or migrations executed; zero credentials printed.

---

## 1. Executive Summary

A strictly read-only inspection of CreatorMitra's Supabase PostgreSQL `17.12` instance revealed a **critical pre-migration exposure pattern in `public` schema defaults**:

1. **Default Privileges Auto-Expose Future Tables to Data API Roles (`HIGH`):** PostgreSQL default privileges (`pg_default_acl`) for both `postgres` (the role that will run Alembic) and `supabase_admin` in schema `public` currently grant **full `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER`, and `MAINTAIN` (`arwdDxtm`)** on every newly created table—plus `rwU` on sequences and `X` on functions—to **`anon`**, **`authenticated`**, and **`service_role`**.
2. **`public` Schema `USAGE` Granted Globally (`HIGH`):** Schema `public` currently grants `USAGE` to **`PUBLIC`**, **`anon`**, **`authenticated`**, and **`service_role`**.
3. **RLS Is Off by Default on New Tables:** No tables currently exist in `public` (`0` tables, `0` policies). Any table created by Alembic `0002` (`users`, `user_roles`, `user_sessions`, `data_sources`, `data_import_jobs`) or future `0003` (`social_accounts`, `oauth_tokens`) will be created with **Row-Level Security disabled (`relrowsecurity = false`)** unless hardened.
4. **FastAPI `postgres` Role Compatibility Confirmed:** FastAPI/Alembic connects as `postgres`, which inherits `pg_database_owner` (`USAGE` + `CREATE` on `public`) and holds `rolbypassrls = true`. Therefore, revoking `public` schema/table/default privileges from `PUBLIC`, `anon`, `authenticated` (and `service_role`), enabling fail-closed RLS on `public` tables, and disabling Supabase Data API will **not** break FastAPI or Alembic operations.

**Verdict:** **CONDITIONAL GO** — Proceed to Stage 3B (`alembic upgrade head` for `0001` and `0002`) **only if paired with or immediately followed by** explicit Supabase Data API & PostgreSQL privilege hardening **before** any real user data is inserted or exposed.

---

## 2. Role and Privilege Matrix (Verified Facts vs. Uninspectable Control Plane)

### 2.1 Database Roles & Capabilities (`pg_roles` + `pg_auth_members`)

| Role | Can Login (`rolcanlogin`) | Superuser (`rolsuper`) | Create DB / Role | `rolbypassrls` | Inherited / Notable Memberships & Role Settings |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`anon`** | `False` | `False` | `False` / `False` | `False` | Member granted to `authenticator`, `postgres`, `supabase_realtime_admin`; `statement_timeout=3s` |
| **`authenticated`** | `False` | `False` | `False` / `False` | `False` | Member granted to `authenticator`, `postgres`, `supabase_realtime_admin`; `statement_timeout=8s` |
| **`service_role`** | `False` | `False` | `False` / `False` | **`True`** | Member granted to `authenticator`, `postgres`, `supabase_realtime_admin` *(bypasses RLS if grants exist)* |
| **`authenticator`** | `True` | `False` | `False` / `False` | `False` | PostgREST login role (`rolinherit=False`); can `SET ROLE` to `anon`, `authenticated`, `service_role`; `session_preload_libraries=supautils, safeupdate`, `statement_timeout=8s`, `lock_timeout=8s` |
| **`postgres`** | `True` | `False` | `True` / `True` | **`True`** | CreatorMitra FastAPI & Alembic role; member of `pg_database_owner`, `supabase_privileged_role`, `pg_read_all_data`, `pg_monitor`, `pg_signal_backend`, `pg_create_subscription`, `anon`, `authenticated`, `service_role`, `authenticator`; `search_path="\$user", public, extensions` |
| **`pg_database_owner`** | `False` | `False` | `False` / `False` | `False` | Owns `public` schema (`pg_database_owner=UC/pg_database_owner`); `postgres` is a member |
| **`PUBLIC` (pseudo-role)** | N/A | N/A | N/A | N/A | Implicit baseline role inherited by all database roles (`=U` on `public` schema) |

### 2.2 `public` Schema Privileges (`pg_namespace.nspacl` & `has_schema_privilege`)

Observed `public` ACL: `{pg_database_owner=UC/pg_database_owner,=U/pg_database_owner,postgres=U/pg_database_owner,anon=U/pg_database_owner,authenticated=U/pg_database_owner,service_role=U/pg_database_owner}`

| Role | `USAGE` on `public` | `CREATE` on `public` | Effective Impact |
| :--- | :--- | :--- | :--- |
| **`anon`** | `True` | `False` | Can resolve objects in `public` via PostgREST |
| **`authenticated`** | `True` | `False` | Can resolve objects in `public` via PostgREST |
| **`service_role`** | `True` | `False` | Can resolve objects in `public` via PostgREST |
| **`authenticator`** | `True` *(via `PUBLIC`)* | `False` | Can switch to `anon`/`authenticated`/`service_role` inside `public` |
| **`PUBLIC`** | `True` | `False` | Any database role inherits `USAGE` on `public` |
| **`postgres`** | **`True`** | **`True`** *(via `pg_database_owner`)* | Full schema `USAGE` and `CREATE` for Alembic DDL & FastAPI runtime |

---

## 3. Default Privilege Analysis (`pg_default_acl`)

Inspected `pg_default_acl` entries for schema `public`:

| Creator Role (`defaclrole`) | Object Type | Observed Default ACL (`defaclacl`) | Meaning for Future Alembic Tables / Sequences / Functions |
| :--- | :--- | :--- | :--- |
| **`postgres`** *(Alembic / FastAPI role)* | Tables (`r`) | `{postgres=arwdDxtm/postgres, anon=arwdDxtm/postgres, authenticated=arwdDxtm/postgres, service_role=arwdDxtm/postgres}` | **Every table created by `postgres` in `public` automatically grants full CRUD + `TRUNCATE` + `TRIGGER` + `REFERENCES` + `MAINTAIN` to `anon`, `authenticated`, and `service_role`.** |
| **`postgres`** | Sequences (`S`) | `{postgres=rwU/postgres, anon=rwU/postgres, authenticated=rwU/postgres, service_role=rwU/postgres}` | Every sequence in `public` grants `USAGE`, `SELECT`, `UPDATE` to `anon`, `authenticated`, and `service_role`. |
| **`postgres`** | Functions (`f`) | `{postgres=X/postgres, anon=X/postgres, authenticated=X/postgres, service_role=X/postgres}` | Every function in `public` grants `EXECUTE` to `anon`, `authenticated`, and `service_role`. |
| **`supabase_admin`** | Tables / Sequences / Functions | Same `arwdDxtm` / `rwU` / `X` grants for `postgres`, `anon`, `authenticated`, `service_role` | Tables created by Supabase admin tools in `public` also expose full privileges by default. |

*(Additional observed `pg_default_acl` entries apply to Supabase-managed schemas `storage`, `extensions`, `graphql`, `graphql_public`, `realtime`, and `auth`.)*

---

## 4. RLS & Supabase Data API Exposure Analysis

### 4.1 Verified SQL Facts
- **Existing `public` Objects:** `0` tables, `0` views, `0` sequences, `0` functions, `0` triggers, `0` RLS tables, and `0` RLS policies (`public_rls_tables = []`, `public_policies = []`).
- **Observed Database Event Triggers (`pg_event_trigger`):** `issue_graphql_placeholder`, `issue_pg_cron_access`, `issue_pg_graphql_access`, `issue_pg_net_access`, `pgrst_ddl_watch`, `pgrst_drop_watch`. Notice **none** of these triggers automatically enable RLS on newly created `public` tables; `pgrst_ddl_watch` / `pgrst_drop_watch` notify PostgREST to reload its schema cache whenever tables are added or altered in exposed schemas.
- **PostgREST Settings in DB (`pg_settings` / `pg_db_role_setting`):** `pgrst.*` query returned `[]` (no DB-level `pgrst.db_schemas` override stored in `pg_db_role_setting`). `authenticator` enforces `supautils` + `safeupdate`.

### 4.2 Uninspectable Settings Through SQL *(Explicit Boundary)*
SQL queries against PostgreSQL **cannot** verify the following Supabase control-plane settings:
1. Whether **Supabase Data API (PostgREST)** is currently enabled or disabled in the Supabase Dashboard (**Project Settings → Data API**).
2. Which schemas (`public`, `graphql_public`) are listed in Dashboard **Exposed schemas**.
3. Whether `anon` / `service_role` API keys have been disabled/rotated or are actively accepted at the API gateway (`https://<project-ref>.supabase.co/rest/v1/...`).
4. Supabase Dashboard network restrictions / IP allowlists.

### 4.3 Exposure Verdict for Newly Created `public` Tables
- **If Supabase Data API remains enabled with `public` exposed (the standard Supabase project default):** As soon as Alembic creates `users`, `user_roles`, `user_sessions`, `data_sources`, and `data_import_jobs` (and later `social_accounts` / `oauth_tokens`), PostgREST will reload its schema cache via `pgrst_ddl_watch`, and anyone with the project's `anon` key will immediately have **unrestricted `SELECT`, `INSERT`, `UPDATE`, `DELETE`, and `TRUNCATE` privileges** on CreatorMitra's tables because RLS is disabled by default and `pg_default_acl` grants `arwdDxtm` to `anon` and `authenticated`.

---

## 5. FastAPI Database Access & Compatibility Analysis

CreatorMitra's architecture ([`DECISIONS.md`](../03-architecture/DECISIONS.md) `AD-011`, `AD-012`) requires:
- **Instagram-exclusive application authentication** (`users`, `social_accounts`, `oauth_tokens`) handled by FastAPI.
- **FastAPI-managed application sessions** (`user_sessions` HttpOnly cookies).
- **Zero Supabase Auth dependency** (`auth.*` unused).
- **SQLAlchemy 2.x + Alembic** targeting `public` tables via `postgres` over Session Pooler / Direct Connection.

**Why Hardening Preserves Full FastAPI & Alembic Functionality:**
1. **`postgres` Owns Created Objects & Holds `rolbypassrls = True`:** Tables created via Alembic run as `postgres`, making `postgres` the table owner (`ALL` privileges implicitly retained). Even with RLS enabled (`ENABLE ROW LEVEL SECURITY`) and zero policies for `anon`/`authenticated`, `postgres` retains full access via both table ownership and `rolbypassrls = true`.
2. **`public` Schema `USAGE` & `CREATE` via `pg_database_owner`:** Revoking `USAGE` on `public` from `PUBLIC`, `anon`, `authenticated`, and `service_role` does **not** affect `postgres`, which retains `USAGE` + `CREATE` via `pg_database_owner` and explicit `postgres` schema grants.
3. **`pg_default_acl` Changes Are Role-Scoped:** Updating `ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public ...` to revoke `anon`, `authenticated`, and `service_role` defaults leaves `postgres=arwdDxtm/postgres` untouched.

---

## 6. Prioritized Security Risks

| Risk ID | Severity | Finding | Impact If Unmitigated |
| :--- | :--- | :--- | :--- |
| **`SEC-SB-01`** | **Critical** | `pg_default_acl` grants `arwdDxtm` on all future `postgres`-created `public` tables to `anon` and `authenticated`, and RLS defaults to `OFF`. | Any future `public` table (`users`, `user_sessions`, `oauth_tokens`) created by Alembic becomes immediately readable/writable via Supabase Data API (`anon` JWT) if Data API is active. |
| **`SEC-SB-02`** | **High** | `service_role` holds `rolbypassrls = true` plus `arwdDxtm` default privileges and `USAGE` on `public`. | Enabling RLS alone does **not** block `service_role`; if Data API is enabled and a `service_role` key leaks, `service_role` bypasses RLS unless Data API is disabled or grants are revoked. |
| **`SEC-SB-03`** | **Medium** | `PUBLIC` (`=U`) and `anon`/`authenticated` hold `USAGE` on schema `public`, and `pg_default_acl` grants `rwU`/`X` on sequences and functions. | Allows schema/sequence/function invocation if Data API or secondary DB roles are reachable. |
| **`SEC-SB-04`** | **Medium (Post-MVP Hardening)** | FastAPI runtime currently connects as `postgres` (which has `rolcreaterole`, `rolcreatedb`, `rolbypassrls`, and `CREATE` in `public`). | Violates runtime least privilege if FastAPI were ever compromised with SQL injection (can execute DDL). Acceptable for Stage 3B migrations & early dev; consider a dedicated `creatormitra_app` DML-only runtime role prior to public launch (`Phase 12`). |

---

## 7. Recommended Hardening Actions (Not Yet Applied — Awaiting Authorization)

To enforce **defense-in-depth** fully compatible with `AD-011` + `AD-012` (FastAPI + SQLAlchemy + Alembic, zero Supabase Auth):

### Layer 1 — Supabase Control Plane *(Manual Dashboard Action)*
1. In Supabase Dashboard (**Project Settings → Data API**), **disable the Data API** (or remove `public` and `graphql_public` from **Exposed schemas**) since 100% of API access goes through FastAPI (`AD-012`).

### Layer 2 — PostgreSQL `public` Schema & Default Privilege Lockdown *(Run as `postgres` Before `0001`/`0002`)*
```sql
-- 1. Lock down schema USAGE on public for Data API and PUBLIC pseudo-role
REVOKE USAGE ON SCHEMA public FROM PUBLIC, anon, authenticated, service_role;
GRANT USAGE, CREATE ON SCHEMA public TO postgres;

-- 2. Stop PostgreSQL from auto-granting future Alembic tables/sequences/functions in public
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    REVOKE ALL ON TABLES FROM PUBLIC, anon, authenticated, service_role;

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    REVOKE ALL ON SEQUENCES FROM PUBLIC, anon, authenticated, service_role;

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    REVOKE ALL ON FUNCTIONS FROM PUBLIC, anon, authenticated, service_role;
```
*(Note: Because `postgres` is not `supabase_admin`, `ALTER DEFAULT PRIVILEGES FOR ROLE supabase_admin ...` can be omitted if Supabase tools are unused in `public`, or executed via Supabase SQL Editor if needed; `postgres` is the role running Alembic.)*

### Layer 3 — Per-Table Defense-in-Depth After Migrations (`0002`, future `0003`+)
- Even with Layer 1 & Layer 2 in place, enable fail-closed RLS (zero permissive policies for `anon`/`authenticated`) and explicit `REVOKE ALL` on every created `public` table (`users`, `user_roles`, `user_sessions`, `data_sources`, `data_import_jobs`, future `social_accounts`, `oauth_tokens`) — either inside migration DDL/hooks or as a verified post-migration step:
  ```sql
  ALTER TABLE public.<table> ENABLE ROW LEVEL SECURITY;
  REVOKE ALL ON TABLE public.<table> FROM PUBLIC, anon, authenticated, service_role;
  ```
- **Verify Compatibility:** Re-test `SELECT`/`INSERT`/`DELETE` rollback and `alembic check` via FastAPI (`postgres`) after hardening to prove FastAPI/Alembic access stays 100% intact while `SET ROLE anon` / `SET ROLE authenticated` fail with `permission denied`.

### Layer 4 — Optional Pre-Launch Least-Privilege Runtime Role (`Phase 12`)
- Separate migration credentials (`postgres` in `DIRECT_DATABASE_URL`) from runtime FastAPI credentials (`creatormitra_app` role with `NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS` and DML-only grants on CreatorMitra `public` tables).

---

## 8. GO / NO-GO Recommendation

- **CONDITIONAL GO for Stage 3B (`alembic upgrade head` for `0001` & `0002`):**
  - Safe to apply `0001` and `0002` **provided** Layer 1 (disable Data API / remove `public` from Exposed schemas in Supabase Dashboard) and Layer 2 + Layer 3 (revoke `PUBLIC`/`anon`/`authenticated`/`service_role` schema + default privileges and enable fail-closed RLS on `public` tables) are executed **before** any real user accounts, sessions, or tokens are persisted.
  - **Recommended Sequence:** Authorize Layer 2 SQL lockdown → run Stage 3B (`0001` + `0002` + table RLS/grant verification) → confirm Layer 1 in Supabase Dashboard.
