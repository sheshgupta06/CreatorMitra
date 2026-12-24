# CreatorMitra — Stage 3B Step 0 Verification Report (Supabase Data API Exposure)

**Document ID:** `CM-OPS-008` *(Updated Post-Dashboard Update)*  
**Stage:** Stage 3B — Step 0 Prerequisite Verification *(Strictly Read-Only)*  
**Primary References:** [`SUPABASE_SECURITY_LOCKDOWN_FINAL_PLAN.md`](./SUPABASE_SECURITY_LOCKDOWN_FINAL_PLAN.md) (`CM-OPS-007`), [`SUPABASE_SECURITY_LOCKDOWN_PLAN.md`](./SUPABASE_SECURITY_LOCKDOWN_PLAN.md) (`CM-OPS-005`), [`SUPABASE_PRE_MIGRATION_SECURITY_AUDIT.md`](./SUPABASE_PRE_MIGRATION_SECURITY_AUDIT.md) (`CM-OPS-004`), [`DECISIONS.md`](../03-architecture/DECISIONS.md) (`AD-011`, `AD-012`)  
**Verification Posture:** **Strictly Read-Only** — zero DDL, zero DML, zero privilege/RLS edits, zero Alembic migrations (`0001`–`0003` untouched), zero code changes, zero secrets printed.

---

## 1. Overall Verification Result

### **STATUS: USER-CONFIRMED (Dashboard Data API Disabled) / TECHNICALLY UNVERIFIED INDEPENDENTLY — NO INDEPENDENT `PASS` CLAIMED**

Per strict audit policy, **Step 0 cannot be marked as an independent technical `PASS`**:
1. **User-Confirmed State:** You reported manually disabling **Enable Data API** in the Supabase Dashboard.
2. **Independent Verification Outcome (`task-986`):** Neither PostgreSQL catalog inspection nor unauthenticated HTTPS probes can independently confirm that PostgREST / `public` / `graphql_public` are disabled behind the Supabase API gateway:
   - PostgreSQL stores **no** `pgrst.*` configuration overrides in `pg_settings` or `pg_db_role_setting`.
   - Unauthenticated `GET /rest/v1/` and `GET /graphql/v1` return Kong `401 No API key found in request` regardless of PostgREST state behind the gateway (and `backend/.env` intentionally stores no `anon` or `service_role` API keys per `AD-012`).
   - At the PostgreSQL SQL layer (prior to Step 1), `public` still grants `USAGE=True` to `PUBLIC`, `anon`, `authenticated`, `service_role`, and `authenticator`, `graphql_public` still grants `USAGE=True` to `anon`, `authenticated`, and `service_role`, and `pg_default_acl` still grants `arwdDxtm`.

---

## 2. Check-by-Check Summary

| Check | Classification | Observed Evidence (`task-986`) |
| :--- | :--- | :--- |
| **1. Whether `public` & `graphql_public` are still exposed** | **Unverified via Control Plane; Exposed in SQL ACLs** | **HTTPS:** `/rest/v1/` & `/graphql/v1` without `apikey` returned Kong `401` (gateway blocks before PostgREST). **SQL:** `public` (`PUBLIC`, `anon`, `authenticated`, `service_role`, `authenticator`) and `graphql_public` (`anon`, `authenticated`, `service_role`) still hold `USAGE=True`. |
| **2. Whether Data API is disabled / schemas removed from exposed schemas** | **User-Confirmed Only *(Technically Unverified)*** | User confirmed disabling **Enable Data API** in Supabase Dashboard; PostgreSQL `pgrst_pg_settings` remains `[]`, `authenticator.rolcanlogin` remains `True`, and `pgrst_ddl_watch` / `issue_graphql_placeholder` event triggers remain enabled (`b'O'`). |
| **3. Whether current DB configuration prevents PostgREST access to future CreatorMitra tables** | **Not Yet Verified at SQL Layer *(Pending Step 1 & Step 3)*** | Without Step 1 (`REVOKE` + `ALTER DEFAULT PRIVILEGES`) and Step 3 (`ENABLE ROW LEVEL SECURITY`), database protection depends solely on the user-confirmed Dashboard toggle, not PostgreSQL-enforced ACLs/RLS. |
| **4. Consistent with custom FastAPI auth architecture (`AD-011`, `AD-012`)?** | **Yes for App Secrets; DB Hardening Pending Step 1 & Step 3** | FastAPI connects strictly via Session Pooler (`postgres` + `TLSv1.3`) with zero `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, or Supabase Auth dependency. |

---

## 3. Dashboard-Confirmed vs. SQL-Inferred vs. Unverifiable Findings

### 3.1 Dashboard-Confirmed Settings *(User Attestation Only)*
- **Enable Data API:** Reported disabled manually by the user in **Supabase Dashboard → Project Settings → Data API**.

### 3.2 Directly Observed Database & Gateway State (`task-986`)
- **Roles (`pg_roles`):** `authenticator` retains `rolcanlogin = True` and `rolconfig = ['session_preload_libraries=supautils, safeupdate', 'statement_timeout=8s', 'lock_timeout=8s']`; `anon` (`statement_timeout=3s`), `authenticated` (`statement_timeout=8s`), `service_role` (`None`).
- **Role/DB Settings (`pg_db_role_setting`, `pg_settings`):** `pgrst_pg_settings = []`; `all_db_role_settings` shows zero `pgrst.*` settings.
- **Event Triggers (`pg_event_trigger`):** `pgrst_ddl_watch`, `pgrst_drop_watch`, `issue_graphql_placeholder`, and `issue_pg_graphql_access` remain `b'O'`.
- **Schema `USAGE` ACLs (`pg_namespace`, `has_schema_privilege`):**
  - `public`: `USAGE=True` for `public` (`=U`), `anon`, `authenticated`, `service_role`, and `authenticator`.
  - `graphql_public`: `USAGE=True` for `anon`, `authenticated`, and `service_role` (`False` for `public` and `authenticator`).
- **Public HTTPS Gateway Probes (Project Ref Redacted):**
  - `GET https://<redacted_ref>.supabase.co/rest/v1/` → `401` (`{"message":"No API key found in request","hint":"No \`apikey\` request header or url param was found."}`)
  - `GET https://<redacted_ref>.supabase.co/graphql/v1` → `401` (`{"message":"No API key found in request","hint":"No \`apikey\` request header or url param was found."}`)

### 3.3 Settings That Cannot Be Verified Through SQL or Unauthenticated Probes
- Live Supabase Dashboard **Enable Data API** toggle state (`ON` vs `OFF`).
- Control-plane PostgREST `PGRST_DB_SCHEMAS` environment configuration (`public`, `graphql_public`).
- Kong gateway behavior *after* `apikey` validation (requires an `anon` or `service_role` key, which is intentionally omitted from `backend/.env` per `AD-012`).

---

## 4. Remaining Risks & Recommended Next Step

- **Residual Risk (`S0-04`):** Because Dashboard Data API disablement is user-confirmed rather than independently proven over HTTP, and PostgreSQL `public` schema/default privileges remain open prior to Step 1, proceeding straight to `0002` migrations without Step 1 + Step 3 SQL lockdown would rely solely on the unverified Dashboard control-plane state.
- **Recommended Path Forward (Defense-in-Depth):**
  1. *(Optional if you want independent control-plane proof before Step 1)*: Locally run a `curl` / `Invoke-RestMethod` check using your Dashboard `anon` key against `https://<project-ref>.supabase.co/rest/v1/` (without sharing the key in chat) to confirm `404`/`Data API disabled`.
  2. **Authorize Step 1 SQL Lockdown Now:** Executing Step 1 (`REVOKE ALL ON SCHEMA public` + `ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public`) **before** Step 2 (`0001` & `0002`) provides **independent, PostgreSQL-verifiable protection** (`has_schema_privilege = False`, locked `pg_default_acl`) regardless of control-plane visibility, followed immediately by Step 2 (`0001`/`0002`), Step 3 (table RLS + `REVOKE ALL ON ALL ...`), and Step 4 verification probes.

Awaiting your explicit authorization before executing Step 1 or any migrations.
