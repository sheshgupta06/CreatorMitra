# CreatorMitra — Project Changelog

**Document ID:** `CM-PM-006`  
**Maintained Since:** `2026-12-11` *(Updated `2026-12-13`)*  
**Primary References:** [`OVERALL_PROJECT_STATUS.md`](./OVERALL_PROJECT_STATUS.md), [`OVERALL_IMPLEMENTATION_ROADMAP.md`](./OVERALL_IMPLEMENTATION_ROADMAP.md), [`DECISIONS.md`](../03-architecture/DECISIONS.md)

---

## `[2026-12-13]` — Overall Project Reconciliation & Meta Unified Login Recording
- **Added Status & Governance Suite:** Created [`OVERALL_PROJECT_STATUS.md`](./OVERALL_PROJECT_STATUS.md), [`OVERALL_IMPLEMENTATION_ROADMAP.md`](./OVERALL_IMPLEMENTATION_ROADMAP.md), [`UNIFIED_LOGIN_CONFIGURATION_STATUS.md`](../07-meta-integration/UNIFIED_LOGIN_CONFIGURATION_STATUS.md), and `PROJECT_CHANGELOG.md`.
- **Preserved Core Product (`Modules 1–12`, `Phases 1–12`):** Reaffirmed CreatorMitra as an AI-Powered Creator Intelligence & Growth Platform (`PD-003`), registering **Comment-to-DM Automation** strictly as an additional **Proposed Module 13**.
- **Recorded Meta Unified Login Setup:** Logged newly configured **Meta Instagram API with Unified Login** using **System User Access Token (SUAT)** and `3` selected permissions (`instagram_basic`, `instagram_manage_messages`, `instagram_manage_comments`); flagged **multi-user SaaS compatibility as unverified until tested**, Insights permission gap, and `5` pending Meta dashboard/review items.

## `[2026-12-13]` — Phase 4.3.0: Instagram OAuth Pre-Implementation Readiness Audit
- **Completed Pre-Implementation Audit (`CM-ENG-017`):** Audited backend/frontend modules, `pip list` packages, Alembic `0003` hooks, and official Meta Instagram Login docs (`v27.0`), producing [`PHASE_4_3_0_OAUTH_READINESS_AUDIT.md`](../04-engineering/PHASE_4_3_0_OAUTH_READINESS_AUDIT.md) with a `Stage 4.3.1`–`4.3.10` plan.
- **Key Findings:** Identified missing `cryptography` package (`requirements.txt`), missing frontend `/api/v1/*` proxy (`AD-014`), `TOKEN_ENCRYPTION_KEYS` / `TOKEN_ENCRYPTION_ACTIVE_KEY_VERSION` naming reconciliation, and pre-`4.3.8` narrow `0004` `SECURITY DEFINER` deletion helper requirement for unauthenticated `POST /api/v1/instagram/data-deletion` under `creatormitra_app` RLS.

## `[2026-12-13]` — Phase 4.2.1: Pre-Phase 4.3 Security Remediation
- **Remediated `GAP-01`–`GAP-05` (`CM-ENG-016`):**
  - Updated `require_role()` in [`backend/app/core/security.py`](../../backend/app/core/security.py) to enforce [`get_active_principal_and_db()`](../../backend/app/core/security.py#L138-L149) (active DB status, `deleted_at IS NULL`, authoritative DB role, and transaction-local `app.current_user_id`).
  - Added centralized `access_cookie_name` and `refresh_cookie_name` settings + non-empty validators in [`config.py`](../../backend/app/core/config.py) and [`backend/.env.example`](../../backend/.env.example), removing hardcoded `"cm_access_token"` lookup in `extract_bearer_or_cookie_token()`.
  - Added `4` new security regression tests (plus positive/Referer CSRF checks) across `test_config.py`, `test_exceptions_and_logging.py`, `test_user_isolation.py`, and `test_rls_and_runtime_role.py`.
- **Verification:** **`26 passed, 0 failed, 0 skipped`** (`pytest -v` against local `creatormitra_test` `:55432`), **`ruff`** clean, **`mypy`** clean (`37` files) -> **`GO` for Phase 4.3**.

## `[2026-12-13]` — Phase 4.2 Audit & Phase 4.2 Database Foundation Implementation
- **Database & RLS Implementation (`CM-ENG-014`):**
  - Created verified pre-`0003` external backups (`supabase_pre_0003_public.dump` `21,318` B / `.sql` `15,746` B).
  - Provisioned `creatormitra_app` runtime role (`LOGIN`, `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOREPLICATION`, `NOBYPASSRLS`, `0` owned tables) on Supabase PostgreSQL `17.12` via Supavisor Session Pooler (`TLSv1.3`).
  - Applied Alembic migration [`0003_instagram_auth_foundation.py`](../../backend/migrations/versions/0003_instagram_auth_foundation.py) (`users` Instagram alignment, `user_roles` `'user'`/`'admin'` + `uq_user_roles_single_admin`, `social_accounts`, `oauth_tokens`, `data_deletion_requests`, `9/9` RLS-locked tables, `12` `TO creatormitra_app` policies, `3` `search_path`-pinned `SECURITY DEFINER` helpers, and runtime least-privilege grants).
  - Cut over runtime `DATABASE_URL` in `backend/.env` to `creatormitra_app` while keeping `DIRECT_DATABASE_URL` pinned to `postgres`; passed `22/22` tests, `ruff`, `mypy`.
- **Post-Implementation Security Audit (`CM-ENG-015`):** Verified `9/9` RLS tables, live rolled-back bidirectional two-user isolation on Supabase, GUC reset after `ROLLBACK`, `SECURITY DEFINER` `proconfig` & `EXECUTE` lockdown, Data API SQL lockdown, and identified `GAP-01`–`GAP-07` (`CONDITIONAL GO`, `GAP-01`–`GAP-05` subsequently closed in Phase `4.2.1`).

## `[2026-12-13]` — Phases 4.1–4.1.3 & Supabase Stage 1–3B Readiness
- **Architecture Decisions (`AD-013`–`AD-015`):** Approved dedicated `creatormitra_app` (`NOBYPASSRLS`) role + RLS isolation, Single-Origin Edge Proxy (`app.creatormitra.com`), and Single Super Admin owner policy (`'user'` canonical normal role).
- **Supabase Readiness & Lockdown (Stages 1–3B):** Configured dual-URL `Session Pooler` + `DIRECT_DATABASE_URL`, verified Supabase TLS connectivity, confirmed Dashboard Data API disablement (`CM-OPS-008`), revoked public schema/default ACLs (Step 1), applied `0001` & `0002` (Step 2), enabled table RLS (Step 3), and passed isolated negative role probes (Step 4) in [`SUPABASE_SECURITY_LOCKDOWN_FINAL_PLAN.md`](../06-deployment/SUPABASE_SECURITY_LOCKDOWN_FINAL_PLAN.md).
- **Local Test Isolation (`CM-ENG-010`–`CM-ENG-012`):** Fixed `.env` leakage in unit tests (`_env_file=None`), validated local Docker `creatormitra-postgres` remapped cleanly to host port `:55432` avoiding native Windows PostgreSQL on `:5432` (`20/20` tests passing).

## `[2026-12-12]` — Phase 3, Phase 3.1 Remediation & Instagram-Exclusive Auth Docs (`AD-011`, `AD-012`)
- **Project Scaffolding & Remediation (`CM-ENG-005`, `CM-ENG-006`):** Built Next.js `15` App Router + Tailwind (`DD-001`) + FastAPI modular monolith + PostgreSQL/Redis Docker Compose; added `0002_core_auth_and_ingestion_foundation`, `SessionService` rotation/reuse detection, explicit CORS/CSRF/startup secret validation (`AD-009`, `AD-010`), and upgraded `vitest` to `5.1.2` resolving `6/8` frontend npm advisories (`19` backend + `4` frontend tests passing).
- **Instagram-Exclusive Auth Pivot (`AD-011`, `AD-012`):** Eliminated email/password and Google auth from requirements/flows; adopted `"Continue with Instagram"` exclusive auth and Supabase managed PostgreSQL without Supabase Auth; published [`INSTAGRAM_AUTH_ARCHITECTURE.md`](../07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md), [`AUTH_IMPLEMENTATION_PLAN.md`](../04-engineering/AUTH_IMPLEMENTATION_PLAN.md), and [`INSTAGRAM_AUTH_IMPLEMENTATION_CHECKLIST.md`](../07-meta-integration/INSTAGRAM_AUTH_IMPLEMENTATION_CHECKLIST.md).

## `[2026-12-11]` — Phases 0, 1 & 2 Foundations (`DD-001`, `PD-001`–`PD-009`, `AD-001`–`AD-008`)
- **Phase 0 (`CM-PM-001`–`003`, `DD-001`):** Produced `10` core product/PM specs from [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf), approved Creator-First MVP (`PD-001`–`PD-005`), and approved Instagram-inspired light-first design system (`DD-001`) in [`DESIGN_SYSTEM.md`](../05-design/DESIGN_SYSTEM.md).
- **Phase 1 & ML Workspace (`CM-RES-001`–`003`, `PD-006`–`PD-009`):** Audited all `6` datasets, quarantined unverified `influencers.txt`, set up `ml/` research workspace, approved 3-source data strategy (`user_upload`, `meta_api`, `synthetic_demo`), and deferred custom ML training (`Phase 10`).
- **Phase 2 Specifications:** Authored [`ARCHITECTURE.md`](../03-architecture/ARCHITECTURE.md), [`DATABASE_SCHEMA.md`](../03-architecture/DATABASE_SCHEMA.md), [`API_SPEC.md`](../03-architecture/API_SPEC.md), [`MCP_SPEC.md`](../03-architecture/MCP_SPEC.md), [`SECURITY.md`](../04-engineering/SECURITY.md), [`TEST_PLAN.md`](../04-engineering/TEST_PLAN.md), and [`META_INTEGRATION_ARCHITECTURE.md`](../07-meta-integration/META_INTEGRATION_ARCHITECTURE.md).
