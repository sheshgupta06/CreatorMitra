# CreatorMitra — Architecture & Design Decisions Log

**Document ID:** `CM-ARC-001`  
**Phase:** Phase 2 — Project Foundation (Updated from Phase 0)  
**Primary Reference:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf)  
**Status:** Active Log (Phase 2)

---

## 1. Purpose

This log records binding architectural, product-engineering, and design decisions across CreatorMitra. Detailed technical ADRs (database schema, API auth, caching, deployment topology) will be appended during Phase 2.

---

## 2. Design Decisions

### `DD-001` — Instagram-Inspired Light-First Design System

- **Date:** 2026-12-11 (Phase 0)
- **Status:** **Approved**
- **Supersedes:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) Section 15 Dark SaaS Color Palette (`#0D0F17`, `#191C2B`, `#8B5CF6`, `#A78BFA`). *(Original Blueprint PDF remains unmodified as historical reference.)*
- **Decision:**
  1. **Light-First MVP Theme:** Launch MVP in **Light Mode only** without a user-facing theme toggle. Architect styling with semantic CSS custom properties/tokens so future Dark Mode support can be added cleanly.
  2. **Brand & Gradient Palette:** Pink `#E1306C`, Orange `#F77737`, Purple `#833AB4`, Blue accent `#405DE6`; primary brand gradient `#833AB4 → #E1306C → #F77737` used **selectively** for primary CTAs, important highlights, brand identity elements, and selected navigation states.
  3. **Neutral & Surface Tokens:** `#FFFFFF` (primary canvas & cards), `#F8FAFC` (secondary surfaces), `#F1F5F9` (muted surfaces), `#E2E8F0` (subtle borders), `#0F172A` (primary text), `#475569` (secondary text), `#64748B` (muted text).
  4. **Typography:** `Geist` for headings and UI; `Inter` for body text and tabular analytics (`tabular-nums` on KPI values).
  5. **Original Branding & Accessibility:** Create original CreatorMitra branding (never clone Instagram's interface or logo); enforce WCAG 2.1 AA contrast, full keyboard navigation, and responsiveness across `320px`, `375px`, `768px`, `1024px`, `1440px`, and `1920px`.
- **Rationale:** Matches the visual expectations of Instagram creators with a clean, legible analytics workspace while preserving high contrast for data-heavy KPI cards and tables.
- **Consequences:**
  - `PRD.md` (`NFR-UX-01`), `USER_STORIES.md` (`US-DASH-01`), `ACCEPTANCE_CRITERIA.md` (`AC-UX-*`), `PRODUCT_CHARTER.md`, and `DESIGN_SYSTEM.md` are aligned to the light-first specification.
  - Component styling in Phase 2+ must strictly use semantic CSS variables and pass WCAG 2.1 AA contrast checks (especially when pairing `#E1306C` or `#F77737` with foreground text).

---

## 3. Baseline Product & Engineering Decisions (Phase 0 & Blueprint Section 24)

| ID | Decision Summary | Status | Source |
| :--- | :--- | :--- | :--- |
| **`PD-001`** | **Creator-First MVP Scope:** Keep Creator, Dashboard, Analytics, AI Growth Strategy, and AI Reel Studio v1 in MVP; defer Brand/Marketer role, Creator Discovery, and Content Calendar to Phase 11. | **Approved** | `Phase 0 Decision #1`, [`MVP_SCOPE.md`](../01-product/MVP_SCOPE.md) |
| **`PD-002`** | **Numbered Documentation Structure:** Use `docs/00-*` through `docs/07-*` instead of flat `docs/*.md`. | **Approved** | `Phase 0 Decision #2`, [`PRODUCT_CHARTER.md`](../00-project-management/PRODUCT_CHARTER.md) |
| **`PD-003`** | **Roadmap Phase Preservation:** Documentation Foundation = Phase 0; preserve Blueprint Phases 1–12 without renumbering. | **Approved** | `Phase 0 Decision #3`, [`MASTER_ROADMAP.md`](../00-project-management/MASTER_ROADMAP.md) |
| **`PD-004`** | **AI Reel Studio v1 Boundary:** Text and metadata-based generation in MVP v1; defer FFmpeg/Whisper video transcription until separately validated. | **Approved** | `Phase 0 Decision #4`, [`MVP_SCOPE.md`](../01-product/MVP_SCOPE.md) |
| **`PD-005`** | **AI Provider Abstraction & Cost Tracking:** Support both Gemini API and OpenAI API via configurable backend abstraction (no hardcoded single-provider logic); defer subscription billing while retaining usage and cost tracking. | **Approved** | `Phase 0 Decision #5`, [`PRD.md`](../01-product/PRD.md) |
| **`AD-001`** | **Modular Monolith + Async Workers:** Next.js App Router + FastAPI + PostgreSQL + Redis/Celery + AWS S3; no premature microservices or Kubernetes. | **Confirmed (Blueprint)** | `BP-S12`, `BP-S24 #11–13` |
| **`AD-002`** | **Auth & Data Pipeline Separation:** Token-layer separation (FastAPI app session vs encrypted Meta OAuth tokens, never collecting IG passwords) and data-provenance separation remain enforced; separate email/Google account creation is **superseded by `AD-011`**. | **Partially Superseded (`AD-011`)** | `BP-S5`, `BP-S6`, `BP-S14`, [`INSTAGRAM_AUTH_ARCHITECTURE.md`](../07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md) |
| **`AD-003`** | **MCP Agent Layer:** Official Python MCP SDK (Streamable HTTP) wrapping FastAPI backend services with per-user auth/isolation and audit logging; no shared global Instagram token. | **Confirmed (Blueprint)** | `BP-S11`, `BP-S24 #10` |
| **`AD-004`** | **Analytics First, Custom ML Later:** Start with Pandas + NumPy + rule-based analytics + LLM APIs; defer custom ML model training until Phase 10 with sufficient verified data. | **Confirmed (Blueprint)** | `BP-S8`–`BP-S10`, `BP-S24 #8–9` |

---

## 4. Phase 1 Closure & Phase 2 Architecture Decisions

| ID | Decision Summary | Status | Rationale & Consequences | Source |
| :--- | :--- | :--- | :--- | :--- |
| **`PD-006`** | **Restricted Raw Storage for `influencers.txt`:** Moved unmodified to `data/raw/influencers_txt/influencers.txt` (`1,207,117` bytes, SHA-256 `8A7BBF463905E446357A3E8484176D0EEB0FBEF25522D730339F8A1A86167555`); provenance marked unverified; prohibited from production, ML training, and public demos until licensing verified. | **Approved** | Preserves raw dataset without violating licensing/compliance rules. | Phase 1 Closure `Decision 1`, [`DATASET_AUDIT_REPORT.md`](../02-research/DATASET_AUDIT_REPORT.md) |
| **`PD-007`** | **Three-Source MVP Data Strategy:** MVP supports strictly separated `user_upload`, `meta_api`, and `synthetic_demo` sources with privacy filtering, provenance badges, and zero reconstruction of unavailable Meta metrics. | **Approved** | Unblocks Phase 4–6 analytics prior to Meta App Review while preventing scraped/unlicensed data contamination. | Phase 1 Closure `Decision 2`, [`ARCHITECTURE.md`](./ARCHITECTURE.md) |
| **`PD-008`** | **Defer Custom ML Training:** Keep `ml/` workspace available as research scaffolds; do not train models or claim ML predictions until sufficient consented, verified data accumulates (Phase 10). | **Approved** | Avoids overfitting/invalid models on audited small/noisy/heuristic datasets (`CM-RES-003`). | Phase 1 Closure `Decision 3`, [`DATASET_AUDIT_REPORT.md`](../02-research/DATASET_AUDIT_REPORT.md) |
| **`PD-009`** | **Mandatory Dataset & PII Security:** Exclude raw datasets from Git; restrict access to files containing emails, phones, commenter details, or tagged-user data; enforce minimization, retention, and deletion workflows. | **Approved** | Protects privacy and prevents compliance breaches (`influencer_database.xlsx` 897 emails/429 phones, `Instagram - Reels.csv` `top_comments`/`tagged_users`). | Phase 1 Closure `Decision 4`, [`SECURITY.md`](../04-engineering/SECURITY.md) |
| **`AD-005`** | **HttpOnly Cookie Auth Baseline (Refined by `AD-014`):** Use short-lived signed JWT access + rotating refresh tokens in `HttpOnly, Secure` cookies (`SameSite=Lax` over same-origin proxy or same-site parent domain `app.*` + `api.*`) with Origin/Referer + CSRF protection. | **Superseded / Refined (`AD-014`)** | Eliminates XSS token theft from `localStorage`; `AD-014` avoids third-party `SameSite=None` breakage across split origins. | [`SECURITY.md`](../04-engineering/SECURITY.md), [`API_SPEC.md`](./API_SPEC.md) |
| **`AD-006`** | **UUIDv4 Keys, Provenance Columns & `ai_usage_logs`:** Use UUID PKs, strict `owner_user_id` scoping, mandatory provenance columns on ingested tables, and dedicated `ai_usage_logs` table for Gemini/OpenAI cost & latency telemetry. | **Proposed (Phase 2)** | Prevents ID enumeration, enforces tenant/provenance isolation, and supports empirical AI provider evaluation (`PD-005`). | [`DATABASE_SCHEMA.md`](./DATABASE_SCHEMA.md) |
| **`AD-007`** | **Async `202 Accepted` Queue Topology:** Execute CSV/JSON ingestion, Pandas analytics, AI Strategy/Reel Studio, and Meta sync in dedicated Celery queues (`ingestion`, `analytics`, `ai_jobs`, `meta_sync`) with `/api/v1/jobs/{job_id}` polling. | **Proposed (Phase 2)** | Keeps FastAPI handlers non-blocking (`NFR-PERF-03`) and isolates rate-limited external APIs. | [`ARCHITECTURE.md`](./ARCHITECTURE.md), [`PERFORMANCE.md`](../04-engineering/PERFORMANCE.md) |
| **`AD-008`** | **Instagram Login (`graph.instagram.com`) + `views` Standard:** Target Instagram API with Instagram Login (`instagram_business_basic`, `instagram_business_manage_insights`), using `views` (never deprecated `impressions`/`plays`) and graceful `<100` follower degradation. | **Proposed (Phase 2)** | Matches verified Meta docs without requiring linked Facebook Pages; App Review & read-field parity remain Phase 7 gates. | [`META_INTEGRATION_ARCHITECTURE.md`](../07-meta-integration/META_INTEGRATION_ARCHITECTURE.md) |
| **`AD-009`** | **Session Persistence & Refresh Token Rotation (`user_sessions`):** Store only SHA-256 refresh token hashes in `user_sessions` with `token_family_id`, `replaced_by_session_id`, `expires_at`, and `revoked_at` / `revoked_reason`; revoke entire family on reuse detection. | **Approved (Phase 3.1)** | Closes Phase 3 audit gap (`CM-ENG-005`) before Auth implementation while preventing token theft replay. | Phase 3.1 Remediation, [`DATABASE_SCHEMA.md`](./DATABASE_SCHEMA.md) |
| **`AD-010`** | **Hardened CORS, CSRF & Startup Secret Validation:** Prohibit wildcard CORS methods/headers/origins; enforce `X-CSRF-Token` + Origin checks on cookie-authenticated mutations; fail startup in `staging`/`production` on missing/weak `JWT_SIGNING_KEY`, dev DB passwords, or insecure cookies. | **Approved (Phase 3.1)** | Eliminates permissive dev defaults from reaching staging/production (`CM-ENG-005`). | Phase 3.1 Remediation, [`SECURITY.md`](../04-engineering/SECURITY.md) |
| **`AD-011`** | **Instagram-Exclusive Authentication ("Continue with Instagram"):** Remove email/password signup, login, password reset, and Google OAuth; authenticate users exclusively via Meta's official Instagram Login OAuth (`instagram_business_basic`, `instagram_business_manage_insights`) for Professional (`Creator`/`Business`) accounts while keeping FastAPI `user_sessions` HttpOnly cookies strictly separate from server-side encrypted `oauth_tokens`. | **Superseded by Proposed `AD-017` *(Pending Migration `0004` Execution)*** | Supersedes email/Google auth in `AD-002`/`BP-S5A`/`PRD`; subsequently audited in `CM-ENG-022` and directed by Owner Option 1 to restore separated platform auth (`AD-017`). | Phase 3-AUTH Mandate, [`INSTAGRAM_AUTH_ARCHITECTURE.md`](../07-meta-integration/INSTAGRAM_AUTH_ARCHITECTURE.md), [`AUTH_IMPLEMENTATION_PLAN.md`](../04-engineering/AUTH_IMPLEMENTATION_PLAN.md) |
| **`AD-012`** | **Supabase Managed PostgreSQL Only (Custom FastAPI Auth Retained):** Use Supabase strictly as managed PostgreSQL (`public` schema via SQLAlchemy 2.x + Alembic); do **not** adopt Supabase Auth (`auth.*` / GoTrue / `@supabase/supabase-js`). | **Approved (Phase 3-AUTH)** | Preserves custom Instagram-exclusive FastAPI auth, `user_sessions` rotation, strict `owner_user_id` isolation, and zero auth vendor lock-in. | Phase 3-AUTH Mandate, [`SUPABASE_MIGRATION_PLAN.md`](../06-deployment/SUPABASE_MIGRATION_PLAN.md) |

---

## 5. Phase 4.1 Approved Architecture Decisions (`AD-013`–`AD-015`)

### `AD-013` — Runtime Database Role (`creatormitra_app` `NOBYPASSRLS`) & Transaction-Scoped RLS Isolation

- **Date:** 2026-12-13 (Approved Phase 4.1 — Option B)
- **Status:** **Approved**
- **Decision:** Adopt **Option B (Dedicated Runtime Role + Database RLS Isolation)** before implementing OAuth endpoints:
  1. **Migrations & Admin Role (`postgres` via `DIRECT_DATABASE_URL`):** Exclusively owns `public` schema objects, executes Alembic migrations (including inline `ALTER TABLE ... ENABLE ROW LEVEL SECURITY`, `REV-04`), and grants narrow DML privileges to `creatormitra_app`. Never used by FastAPI runtime in production.
  2. **Runtime Application Role (`creatormitra_app` via `DATABASE_URL` — Planned / Not Yet Created):** Dedicated `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS` role granted only `USAGE ON SCHEMA public`, `SELECT` ONLY on `public.user_roles` and `public.data_sources` (plus DML on `users`, `user_sessions`, `data_import_jobs`, `social_accounts`, `oauth_tokens`, and `data_deletion_requests` scoped strictly by RLS — **excluding** `public.alembic_version`), and `USAGE, SELECT` on public sequences — zero DDL (`CREATE`, `ALTER`, `DROP`, `TRUNCATE`).
  3. **Transaction-Local Tenant Context:** Every authenticated DB transaction sets transaction-local `SELECT set_config('app.current_user_id', :user_id, true)` (never session-level `SET`, preventing connection-pool leakage) and RLS policies `TO creatormitra_app` *(not yet created)* parse `NULLIF(current_setting('app.current_user_id', true), '')::uuid`. `PUBLIC`, `anon`, `authenticated`, and `service_role` remain zero-policy default-deny (`Stage 3B`). Application-user RLS isolation is **not active yet**.
  4. **Pre-Auth & Webhook Access Rules *(Phase 4.1.1 Reviewed Design)*:** Rather than permissive `USING (true)` policies, three narrow parameterized `SECURITY DEFINER` helpers owned by `postgres` (`SET search_path = pg_catalog, public`, `EXECUTE` granted strictly to `creatormitra_app` and revoked from `PUBLIC`/`anon`/`authenticated`/`service_role`, **not yet created**) cover OAuth callback provisioning (`resolve_or_provision_instagram_user`, strictly denying elevation of existing normal users), atomic refresh rotation (`rotate_refresh_session_by_hash` with `FOR UPDATE` + `users.is_active` validation), and Meta deauthorization (`handle_meta_deauthorize` returning status/boolean only). Monolithic destructive `handle_meta_data_deletion` (`SECURITY DEFINER`) and `get_data_deletion_status` (`SECURITY DEFINER`) are **removed** per Phase 4.1.1 review: data deletion resolves `owner_user_id` + cascades under `creatormitra_app` RLS (`app.current_user_id`) alongside async S3 cleanup, and `GET /data-deletion/{confirmation_code}` queries `data_deletion_requests` via `SECURITY INVOKER` RLS (`app.deletion_confirmation_code`).
- **Consequences:**
  - `DIRECT_DATABASE_URL` must be configured separately from `DATABASE_URL` once `creatormitra_app` is provisioned in Phase 4.2.
  - Custom-role login (`creatormitra_app.<project_ref>`) over Supabase Session Pooler must be verified via a read-only probe immediately after Phase 4.2 role creation.

### `AD-014` — Single-Origin Edge Proxy Cookie Architecture (`UD-13` & `UD-14` Resolved)

- **Date:** 2026-12-13 (Approved Phase 4.1)
- **Status:** **Approved** *(Refines `AD-005`)*
- **Decision:** Standardize on a **Single-Origin Edge Proxy** architecture:
  1. **Production Origin (`https://app.creatormitra.com`):** Browser sends all UI and `/api/v1/*` requests to `app.creatormitra.com`; Next.js / edge proxy forwards `/api/v1/*` internally to FastAPI, preserving `Cookie`, `Origin`, `Referer`, `X-CSRF-Token`, `X-Request-ID`, and `Set-Cookie`.
  2. **Local Development Parity:** Frontend uses relative `NEXT_PUBLIC_API_BASE_URL=/api/v1` and Next.js proxies `/api/v1/*` to FastAPI (`http://127.0.0.1:8000` or `http://backend:8000` in Compose) over local `mkcert` HTTPS, using an HTTPS tunnel solely for live Meta webhook testing.
  3. **Host-Only `SameSite=Lax` Cookies:** `cm_access_token` (`HttpOnly`, `15m`, `Path=/`), `cm_refresh_token` (`HttpOnly`, `14d`, `Path=/api/v1/auth`), `cm_csrf_token` (`HttpOnly=False`, `Path=/`), and `cm_oauth_state` (`HttpOnly`, `600s`, `Path=/api/v1/auth/instagram`) are host-only cookies (`COOKIE_DOMAIN` unset) with `SameSite=Lax` and `Secure=true` over HTTPS/prod, avoiding cross-origin `SameSite=None` breakage and wildcard subdomain exposure.

### `AD-015` — Single Super Admin Owner Policy Under Instagram-Only Auth

- **Date:** 2026-12-13 (Approved Phase 4.1)
- **Status:** **Approved**
- **Decision:** CreatorMitra permits **at most one Super Admin** — the project owner:
  1. **Server Allowlist (`ADMIN_IG_USER_IDS`):** Configured solely via environment variable containing **at most one** authorized canonical Meta Instagram `ig_user_id` (validated at startup to prohibit multiple IDs and never hardcoded in source code; missing value defaults fail-closed to zero admin promotions).
  2. **Verified OAuth Assignment Only:** Role assignment occurs strictly server-side after verified Instagram OAuth authentication (`ig_user_id`). Every other account — including Meta App Admin/Developer/Tester accounts not matching the single owner identity and future public users — receives strictly the normal user role. *(Phase 4.1.2 Confirmed Role Model: migration `0003` records **`'user'`** as the canonical normal internal role replacing `'creator'` in `0002` — `CHECK (role IN ('user', 'admin'))` — because not every registered user is a content creator; `0002`/`core.py` remain unchanged until Phase 4.2 creates `0003`.)*
  3. **Database & API Prohibition of Second Admin:** Migration `0003` adds `CREATE UNIQUE INDEX uq_user_roles_single_admin ON public.user_roles (role) WHERE role = 'admin';` so PostgreSQL physically rejects any second admin row. Zero public admin registration or role-promotion endpoints (removing `PATCH /api/v1/admin/users/{id}/role`) may exist.

### `AD-016` — Dual-Track Meta Integration Strategy: Instagram Login (Primary) & Unified Login (Optional Secondary)

- **Date:** 2026-12-13 (Stage 1 Architecture Preparation)
- **Status:** **Approved**
- **Decision:** Adopt a **Two-Tier Meta Provider Architecture** behind a common internal `MetaOAuthProvider` abstraction while preserving all **12 original CreatorMitra modules** and **12 development phases** (`Proposed Module 13` remains separate):
  1. **Primary Creator Onboarding (`Instagram Login` / Business Login for Instagram):** Independent Instagram Professional (`Creator` and `Business`) users authenticate via `www.instagram.com/oauth/authorize` -> `api.instagram.com/oauth/access_token` -> `graph.instagram.com` (`instagram_business_basic`, `instagram_business_manage_insights`), issuing 60-day refreshable Instagram User Access Tokens without requiring a Meta Business Portfolio or Facebook Page.
  2. **Optional Secondary Business/Agency Path (`Unified Login` / Facebook Login for Business `SUAT`):** Preserved solely as an optional secondary adapter (`www.facebook.com/dialog/oauth` + `config_id` -> `graph.facebook.com/v27.0/oauth/access_token` + `client_business_id`) for business portfolios/agencies, never assumed interchangeable with Instagram Login and gated on `business_management` discovery & multi-account/solo-creator live verification.
  3. **Common Internal Abstraction:** OAuth, token vault (`MultiFernet`), webhook, and Phase 7 sync services interact solely through a provider-agnostic `MetaOAuthProvider` contract, maintaining strict tenant isolation (`creatormitra_app` `NOBYPASSRLS`, `social_accounts (UNIQUE(platform, ig_user_id))`, `oauth_tokens`) across both paths.
- **Consequences:**
  - Stages `4.3.1`–`4.3.7` remain compatible with the deployed `0003` schema without premature `client_business_id` migrations (`0004` adds only the narrow `handle_meta_data_deletion` helper required for Stage `4.3.8`, keeping optional secondary portfolio columns separate until Unified Login is activated).
  - Meta App Dashboard must have *API setup with Instagram login* (`INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET`, HTTPS redirect URI, Creator Tester) confirmed before live Stage `4.3.5`/`4.3.10` testing.

---

## 6. Phase 4.3.2+ Proposed Blueprint-Compliance Auth Correction (`AD-017`)

### `AD-017` — Restore Separated CreatorMitra Platform Authentication & Post-Login Instagram Connection *(Security-Remediated Design — Pending Implementation Approval)*

- **Date:** 2026-12-13 *(Security Remediated 2026-12-14 per `CM-ENG-027`)*
- **Status:** **Proposed — Security Remediated *(Awaiting Explicit Owner Implementation Approval)***
- **Supersedes:** `AD-011` (`Instagram-Exclusive Authentication`) and reconciles `AD-015` (retaining `uq_user_roles_single_admin` while replacing `ADMIN_IG_USER_IDS` auto-promotion with controlled `postgres` CLI bootstrap per `SEC-03`).
- **Decision:** Re-establish [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (`§5A`, `§5B`, `§17`, `§21 Phase 3`, `§24 #3`) as authoritative while preserving all 12 modules and 12 phases:
  1. **CreatorMitra Platform Authentication (`users`, `user_roles`, `user_sessions`, `user_verification_tokens`):** Restore Email + Password (`Argon2id`), `"Continue with Google"` (`OIDC + PKCE` with `nonce`/`email_verified=true`), Mandatory Email Verification before login (`Argon2id` checked prior to status gates per `SEC-05`), Forgot Password, Reset Password (revoking all `user_sessions`), Session Management (`SessionService`), and Blueprint RBAC (`creator`, `brand` deferred Phase 11, `admin`) via corrective Alembic migration [`0004`](../04-engineering/MIGRATION_0004_DESIGN.md).
  2. **Hardened Privilege & Account-Linking Boundaries (`SEC-01`, `SEC-02`, `SEC-03`):** Public `register_email_user()` hardcodes `'creator'` (zero `p_role` parameter); unauthenticated Google login fails closed on unverified email collision and returns `'link_required'` on verified email collision (requiring authenticated linking via `link_google_account_to_user()` after recent re-authentication); single initial Super Admin (`uq_user_roles_single_admin`) is provisioned strictly via controlled `postgres` CLI bootstrap (zero `ADMIN_EMAILS` env auto-promotion).
  3. **Post-Login Instagram OAuth Connection Only:** Restrict Meta Instagram OAuth (`POST /api/v1/instagram/connect` -> `GET /api/v1/instagram/callback`) strictly to **verified, authenticated CreatorMitra users**, keeping [`TokenVaultService`](../../backend/app/modules/auth/token_vault.py) (`MultiFernet` Stage `4.3.2`) and `creatormitra_app` (`NOBYPASSRLS`) RLS intact.
  4. **Webhook & Session Separation (`SEC-04`):** Update `handle_meta_deauthorize` so Meta token revocation marks `social_accounts` + `oauth_tokens` revoked without destroying active CreatorMitra platform `user_sessions`.
- **Consequences:**
  - `AD-012` (Supabase managed PostgreSQL only), `AD-013` (`creatormitra_app` `NOBYPASSRLS`), `AD-014` (Single-Origin Edge Proxy), and `AD-016` (provider-abstracted Meta integration) remain active and compatible.
  - Remediated [`MIGRATION_0004_DESIGN.md`](../04-engineering/MIGRATION_0004_DESIGN.md), [`AUTHENTICATION_ARCHITECTURE_CORRECTION_PLAN.md`](../04-engineering/AUTHENTICATION_ARCHITECTURE_CORRECTION_PLAN.md), [`AUTHENTICATION_API_SPEC.md`](./AUTHENTICATION_API_SPEC.md), and [`MIGRATION_0004_REMEDIATION_REPORT.md`](../04-engineering/MIGRATION_0004_REMEDIATION_REPORT.md) govern implementation once the owner authorizes Migration `0004` execution.
