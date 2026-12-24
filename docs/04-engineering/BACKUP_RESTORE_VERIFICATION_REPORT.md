# CreatorMitra — Backup & Isolated Restore Verification Report (`CM-ENG-028`)

**Document ID:** `CM-ENG-028`  
**Verification Date:** `2026-12-14`  
**Original Backup Artifacts (Unmodified):**
- `supabase_pre_0003_public.dump` (`21,318` bytes, SHA-256 `877b26fa828d8104a544bc572961a4e418acb3e182520b203218d36d773f2dfd`, `47` TOC entries)
- `supabase_pre_0003_public.sql` (`15,746` bytes, SHA-256 `f7822a1049ff5f1f16c10475a73f3c982d5c436b468baa1d272a780f2e48713f`, `445` lines)

**Final Backup Verdict:** **`CONDITIONAL`** *(Backups are intact and 100% recoverable into standard PostgreSQL `18.4` **only after filtering Supabase-specific `SET (pg_attver=...)` lines**; unmodified `.dump` and `.sql` files fail on standard community PostgreSQL.)*

---

## 1. Root Cause of the `pg_attver` Compatibility Failure

- **Live Supabase Read-Only Inspection (`2026-12-14`):**
  - **Engine Version:** `PostgreSQL 17.12 on aarch64-unknown-linux-gnu, compiled by gcc (GCC) 15.2.0, 64-bit`.
  - **Catalog Evidence (`pg_attribute.attoptions`):** Every column in `public` carries Supabase-specific internal metadata `attoptions = ['pg_attver=<id>']` (e.g., `alembic_version.version_num -> ['pg_attver=268460432']`, `data_import_jobs.* -> ['pg_attver=268633600']`).
  - **Dump Interaction:** `pg_dump` version `18.4` read `attoptions` from Supabase `17.12` and emitted `ALTER TABLE ONLY ... ALTER COLUMN ... SET (pg_attver=...);` in both the custom `.dump` archive and plain `.sql` export.
  - Standard community PostgreSQL (`16`, `17`, `18.4`) does **not** recognize `pg_attver` as a valid `ALTER COLUMN ... SET (...)` storage parameter, causing unmodified restores to fail.

---

## 2. Verification Matrix (Isolated Disposable PostgreSQL `18.4` Cluster)

All tests ran against an ephemeral local `initdb` cluster on `127.0.0.1:55443`, completely isolated from live Supabase and existing local databases, and deleted immediately afterward. Original backup files were never modified.

| Check | Command / Target | Status | Exact Observed Output |
| :--- | :--- | :---: | :--- |
| **Checksum & File Integrity** | `sha256` + `pg_restore --list` | **PASS** | `.dump` (`21,318` B, `47` TOC entries, `gzip` custom format `1.16-0`); `.sql` (`15,746` B). |
| **Raw `.dump` Restore** | `pg_restore --no-owner --no-privileges` on `PG 18.4` | **FAIL** | `exit 1`, **`40` SQL errors** (`ERROR: schema "public" already exists`, `ERROR: unrecognized parameter "pg_attver"`, cascading missing-relation errors). |
| **Raw `.sql` Restore** | `psql -v ON_ERROR_STOP=1 -f supabase_pre_0003_public.sql` on `PG 18.4` | **FAIL** | `exit 3`, halted at line `47` (`ERROR: unrecognized parameter "pg_attver"`). |
| **Filtered `.sql` Restore** | In-memory stream excluding `SET (pg_attver=` + `-v ON_ERROR_STOP=1` on `PG 18.4` | **PASS** | **`exit 0` (`FILTERED_SQL_RC: 0`)**! Restored all `6` tables with `rowsecurity = true`, **`60` constraints**, **`16` indexes**, and **`alembic_version = 0002_core_auth_and_ingestion`**. |
| **Schema Upgrade Parity** | `alembic upgrade head` on restored `db_filtered_sql` | **PASS** | **`exit 0`** — cleanly upgraded restored `0002` DB to **`0003_instagram_auth_foundation`**. |
| **Other Schema Data Check** | Live Supabase read-only query (`public.*`, `auth.*`) | **PASS** | `auth.users = 0`, all `8` `public` tables = `0` rows (`alembic_version = 0003_instagram_auth_foundation`). Zero unbacked user data exists anywhere. |

---

## 3. Recovery Feasibility & Pre-`0004` Operational Requirements

1. **Recoverability Conclusion:** Both schema (`6` tables, constraints, indexes, FKs, `ENABLE ROW LEVEL SECURITY`) and `alembic_version` from pre-`0003` are **100% recoverable** into a PostgreSQL `18.4` instance by streaming `supabase_pre_0003_public.sql` with `SET (pg_attver=...)` lines excluded (or restoring directly into Supabase PG where `pg_attver` is registered, avoiding raw `CREATE SCHEMA public` collisions via clean schema handling).
2. **Pre-`0004` Mandatory Backup Gate:** Before running Migration `0004` on live Supabase:
   - Export both custom `.dump` and plain `.sql` from Supabase `public` (and verify `0` or expected rows in `users`, `social_accounts`, `oauth_tokens`, `auth.users`).
   - Run the automated isolated PG `18.4` filtered-SQL restore verification drill (`ON_ERROR_STOP=1` exit `0`, table/RLS/constraint count check, and `alembic current` check) and record checksums in the Phase 4.4 / Milestone 2 execution log.
   - **Never** restore directly over live Supabase without explicit owner disaster-recovery authorization.
