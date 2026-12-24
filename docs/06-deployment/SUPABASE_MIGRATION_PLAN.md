# CreatorMitra — Supabase Managed PostgreSQL Migration Plan

**Document ID:** `CM-OPS-003`  
**Phase:** Phase 3-AUTH Pre-Implementation Plan *(Read-Only)*  
**Primary References:** [`ARCHITECTURE.md`](../03-architecture/ARCHITECTURE.md), [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md), [`DEPLOYMENT.md`](./DEPLOYMENT.md), [`CURRENT_STATE.md`](../04-engineering/CURRENT_STATE.md), [`INSTAGRAM_AUTH_ARCHITECTURE.md`](../07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md)  
**Architecture Decision:** Adopt **Supabase** strictly as **managed PostgreSQL infrastructure** (`public` schema). **Authentication remains 100% custom in FastAPI** (`users`, `user_roles`, `user_sessions`, `social_accounts`, `oauth_tokens` via Instagram Login + HttpOnly JWT/refresh cookies; see `AD-011`). **Do NOT adopt Supabase Auth.**

---

## 1. Boundary: Supabase PostgreSQL Only (No Supabase Auth)

- CreatorMitra connects to Supabase exclusively via standard **PostgreSQL wire protocol (`asyncpg` / `psycopg`)** using SQLAlchemy 2.x and Alembic.
- All CreatorMitra tables reside in the PostgreSQL **`public` schema**.
- Supabase's built-in `auth.*` schema, GoTrue REST endpoints, and `@supabase/supabase-js` client SDK are **not used**—preserving `AD-011`/`AD-012` (Instagram Login OAuth handled by FastAPI + strict `owner_user_id` isolation) and avoiding vendor lock-in.
- Note on Phase 3-AUTH Schema Alignment: Before promoting migrations to Supabase, apply Alembic migration `0003_instagram_exclusive_auth` (aligning `users` for nullable `email`/Instagram Login and adding `social_accounts` + `oauth_tokens`) so the schema matches [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md).

---

## 2. Direct Connection vs. Supabase Pooler Recommendation

Based on verified Supabase PostgreSQL architecture (`supabase.com`):

| Connection Mode | Host / Port | IPv4 / IPv6 | `asyncpg` Prepared Statements | Recommended Use in CreatorMitra |
| :--- | :--- | :--- | :--- | :--- |
| **Direct Connection** | `db.<project-ref>.supabase.co:5432` | **IPv6 native** *(IPv4 requires paid add-on)* | Supported | **Alembic migrations** (`DIRECT_DATABASE_URL`) when runner supports IPv6; otherwise use Session Pooler (`5432`). |
| **Session Pooler** *(Supavisor)* | `aws-<region>.pooler.supabase.com:5432` | **IPv4 + IPv6** | Supported (`statement_cache_size` works) | **Recommended for long-lived Docker/ECS FastAPI backends AND Alembic migrations on IPv4 networks** (`DATABASE_URL` / `DIRECT_DATABASE_URL`). |
| **Transaction Pooler** *(Supavisor)* | `aws-<region>.pooler.supabase.com:6543` | **IPv4 + IPv6** | **FAILS unless disabled** (`statement_cache_size=0`) | Recommended for **high-concurrency / serverless / horizontally scaled workers** **ONLY with** `NullPool` + `statement_cache_size=0` + `prepared_statement_cache_size=0`. **Never run Alembic migrations through `:6543`.** |

### Recommended Configuration Strategy
- **Runtime Application (`DATABASE_URL`):** Support both **Session Pooler (`:5432`)** (with bounded SQLAlchemy pool e.g. `pool_size=5, max_overflow=10`) and **Transaction Pooler (`:6543`)** (with `NullPool` + disabled statement cache toggled via `DATABASE_USE_TRANSACTION_POOLER=true` or port `:6543` detection).
- **Alembic Migrations (`DIRECT_DATABASE_URL`):** Always target a session-capable endpoint (Direct `:5432` or Session Pooler `:5432`)—never Transaction Pooler `:6543`.

---

## 3. Required Environment Variables *(Names Only — Zero Secret Values)*

| Variable Name | Required In | Purpose |
| :--- | :--- | :--- |
| `DATABASE_URL` | All envs | Primary runtime `postgresql+asyncpg://...` DSN (Local Postgres in dev, Supabase Pooler/Session in staging/prod) |
| `DIRECT_DATABASE_URL` | Staging / Prod / CI | Optional session/direct `postgresql+asyncpg://...` DSN used by `migrations/env.py` (falls back to `DATABASE_URL` locally) |
| `DATABASE_SSL_MODE` | All envs | `disable` (local Docker) \| `require` (mandatory for Supabase staging/prod) |
| `DATABASE_USE_TRANSACTION_POOLER` | Staging / Prod | `false` (default/Session/Direct) \| `true` (forces `NullPool` + `statement_cache_size=0` + `prepared_statement_cache_size=0` for port `6543`) |
| `DATABASE_POOL_SIZE` | All envs | SQLAlchemy pool size when not using `NullPool` (existing) |
| `DATABASE_MAX_OVERFLOW` | All envs | SQLAlchemy overflow connections when not using `NullPool` (existing) |
| `TEST_DATABASE_URL` | CI / Local Test | Isolated local test DB (`creatormitra_test`) — **never** pointed at Supabase staging/production |

---

## 4. SSL & TLS Requirements

- Supabase requires encrypted TLS connections (`sslmode=require` / `asyncpg` `ssl="require"`).
- **Critical `asyncpg` Note:** `asyncpg` does not automatically honor libpq `sslmode=require` query parameters in all SQLAlchemy versions without explicit `connect_args`. When `DATABASE_SSL_MODE=require` (or automatically enforced when `APP_ENV in {"staging", "production"}`), `create_engine_from_settings()` and `migrations/env.py` must pass `connect_args={"ssl": "require"}` (or an explicit `ssl.SSLContext`).

---

## 5. Existing Code Modifications Required Before Connecting to Supabase

*(Planned changes only—no code modified during this read-only audit.)*

1. **[`backend/app/core/config.py`](../../backend/app/core/config.py):**
   - Add `direct_database_url: str | None = None`, `database_ssl_mode: Literal["disable", "require"] = "disable"`, and `database_use_transaction_pooler: bool = False`.
   - Update `validate_production_security()` so `staging`/`production` requires `database_ssl_mode == "require"` and rejects unencrypted/local DB URLs.
2. **[`backend/app/database/session.py`](../../backend/app/database/session.py):**
   - Build `connect_args` cleanly: attach `"ssl": "require"` when `database_ssl_mode == "require"`.
   - When `database_use_transaction_pooler` is `True` (or `:6543` is detected), set `poolclass=NullPool` (omitting `pool_size`/`max_overflow`) and set `connect_args["statement_cache_size"] = 0` and `connect_args["prepared_statement_cache_size"] = 0`.
3. **[`backend/migrations/env.py`](../../backend/migrations/env.py):**
   - Resolve `direct_database_url or database_url` so Alembic never runs DDL through a transaction pooler.
   - Pass SSL `connect_args` cleanly to `async_engine_from_config`.
4. **[`backend/.env.example`](../../backend/.env.example) & [`.env.example`](../../.env.example):**
   - Document `DIRECT_DATABASE_URL`, `DATABASE_SSL_MODE`, and `DATABASE_USE_TRANSACTION_POOLER` placeholders.
5. **[`docs/06-deployment/DEPLOYMENT.md`](./DEPLOYMENT.md) & [`DECISIONS.md`](../03-architecture/DECISIONS.md):**
   - Record `AD-011` replacing AWS RDS with Supabase Managed PostgreSQL while keeping custom FastAPI auth.

---

## 6. Environment Separation & Alembic Migration Strategy

| Environment | Database Target | Migration Execution | Test Safety Rule |
| :--- | :--- | :--- | :--- |
| **Local Development** | Docker `postgres:16-alpine` (`creatormitra`) | `docker compose exec backend alembic upgrade head` | Fast, zero cloud dependency, works offline |
| **Automated Test Suite** | Isolated local `creatormitra_test` DB | Ephemeral test fixture `upgrade`/`downgrade` roundtrip | Safety guard rejects non-`*test*` DB names |
| **Supabase Development / Staging** | Dedicated Supabase Staging Project | CI job using `DIRECT_DATABASE_URL` (`SSL=require`) | Separate project & credentials from Production |
| **Supabase Production** | Dedicated Supabase Production Project | Controlled manual/CI release gate via `DIRECT_DATABASE_URL` | Zero destructive tests; pre-migration backup mandatory |

---

## 7. Backup & Rollback Strategy

1. **Managed Backups:** Enable Supabase automated daily backups and Point-in-Time Recovery (PITR) on the production Supabase tier before public launch (`Phase 12`).
2. **Pre-Migration Safety:** Take an on-demand logical backup (`pg_dump --schema=public`) or Supabase snapshot prior to every production Alembic upgrade.
3. **Migration Rollback:** Every migration must provide a verified `downgrade()` tested in `creatormitra_test` before merging. If a production migration fails mid-deploy, PostgreSQL transactional DDL rolls back the schema step atomically; post-deploy regressions revert via tested `alembic downgrade` + backup restore if data loss occurred.
4. **Portability Guarantee:** Because CreatorMitra uses only standard PostgreSQL tables in `public` and zero Supabase-proprietary extensions/Auth triggers, migrating back to AWS RDS or self-hosted PostgreSQL requires only changing `DATABASE_URL`.
