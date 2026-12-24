# CreatorMitra — System, Frontend, Backend, AI & Queue Architecture

**Document ID:** `CM-ARC-002`  
**Phase:** Phase 2 — Project Foundation (Architecture & Specifications)  
**Primary References:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Sections 8, 9, 12, 13, 16, 18), [`PRD.md`](../01-product/PRD.md), [`MVP_SCOPE.md`](../01-product/MVP_SCOPE.md), [`DESIGN_SYSTEM.md`](../05-design/DESIGN_SYSTEM.md), [`DECISIONS.md`](./DECISIONS.md)  
**Status:** Phase 2 Architecture Specification (Pre-Implementation)

---

## 1. High-Level System Architecture

Per Blueprint Sections 12, 13, and 24 (`AD-001`), CreatorMitra is architected as a **6-Layer Modular Monolith + Asynchronous Background Workers** platform. Microservices and Kubernetes are explicitly excluded at inception.

```text
Layer 1 — Client UI (Next.js App Router, TypeScript, Tailwind, shadcn/ui, Recharts)
            Responsive: 320px .. 1920px+ | Light-First Design System (DD-001)
   │ HTTPS (CDN / WAF / Rate Limiting)
Layer 2 — Single-Origin Edge Proxy (AD-014)
            Production: https://app.creatormitra.com (Next.js / Edge proxies /api/v1/* internally to FastAPI)
            Local Dev: Same-origin Next.js proxy (/api/v1/* -> FastAPI, preserving Cookie/Origin/CSRF/Set-Cookie)
   │ Internal HTTP/HTTPS REST (/api/v1/*) & Streamable HTTP (/mcp)
Layer 3 — FastAPI Modular Monolith (Python, Pydantic, SQLAlchemy async)
            ├── auth          (Instagram-exclusive OAuth login/callback, RBAC, `user_sessions` HttpOnly cookies — AD-011)
            ├── ingestion     (CSV/JSON upload validation, PII scrubbing, provenance tagging)
            ├── instagram     (Encrypted `oauth_tokens` vault, Graph API sync adapter, disconnect/deauthorize/data-deletion)
            ├── intelligence  (Profile Intelligence, Content Analyzer, Performance Analytics)
            ├── ai_engine     (Provider abstraction: Gemini/OpenAI, structured output, cost tracking)
            ├── reel_studio   (Text/metadata Reel Studio v1 workflows)
            ├── mcp_server    (Phase 9: Official Python MCP SDK Streamable HTTP adapter)
            └── admin         (Users/roles, data_sources, job/error monitoring, AI telemetry)
   │ Enqueue / Poll / Cache
Layer 4 — Background Processing (Redis Broker + Celery Workers)
            ├── queue: ingestion   (CSV/JSON parsing, cleaning, historical snapshots)
            ├── queue: analytics   (Pandas/NumPy rule-based analysis_reports)
            ├── queue: ai_jobs     (Async LLM Strategy & Reel Studio calls)
            └── queue: meta_sync   (Rate-limited Instagram Graph API sync & token refresh)
   │
Layer 5 — Storage & State (Managed PostgreSQL via Supabase `public` schema [AD-012]: currently `postgres` on `0002` with Stage 3B Data API lockdown; planned Phase 4.2 split into `postgres` migrations-only + `creatormitra_app` `NOBYPASSRLS` runtime with transaction-local `app.current_user_id` RLS [AD-013], Redis Cache/Broker, AWS S3 Private Uploads)
   │
Layer 6 — External Integrations (Meta Instagram API with Instagram Login, Gemini API, OpenAI API, Sentry)
```

### Architectural Boundaries & Enforced Rules
1. **Strict 3-Source MVP Data Strategy (`PD-007`):** Only `user_upload`, `meta_api`, and `synthetic_demo` operate in MVP. Queries must filter explicitly on `source_type` and `owner_user_id`; `synthetic_demo` never mixes into real creator analytics.
2. **Modular Monolith Isolation:** Domain modules (`auth`, `ingestion`, `instagram`, `intelligence`, `ai_engine`, `reel_studio`, `admin`) communicate through typed Python service interfaces and repository layers—never bypassing ownership checks (`FR-AUTH-06`).
3. **No Custom ML in MVP (`PD-008`):** `intelligence` uses deterministic Pandas/NumPy rule-based analytics + `ai_engine` LLM hypotheses. `ml/` remains offline/deferred until Phase 10.
4. **No Video Transcription in MVP v1 (`PD-004`):** `reel_studio` operates on text/metadata only; FFmpeg/Whisper worker queues are excluded from v1 deployment.
5. **Instagram-Exclusive Auth, Single-Origin Proxy & Planned RLS Runtime Isolation (`AD-011`–`AD-015`):** `"Continue with Instagram"` (Meta's **Instagram API with Instagram Login** supporting Professional `Creator`/`Business` accounts only) is the sole login method. Next.js proxies `/api/v1/*` on a single origin (`app.creatormitra.com`, host-only `SameSite=Lax` HttpOnly cookies — `AD-014`). Target Phase 4.2 architecture moves FastAPI runtime to dedicated `creatormitra_app` (`NOBYPASSRLS`) with transaction-local `app.current_user_id` RLS policies (`postgres` reserved strictly for Alembic migrations — `AD-013`; **not yet active**), and restricts `admin` to at most one Super Admin (`ADMIN_IG_USER_IDS` + planned `uq_user_roles_single_admin` — `AD-015`), with normal accounts (including non-owner Meta App Admin/Developer/Tester accounts and future public users) assigned the confirmed `'user'` role in planned migration `0003` (`0002` retains `'creator'` until `0003` executes). Managed PostgreSQL on **Supabase** hosts only `public` schema tables (**no Supabase Auth**). Public external onboarding remains **NO-GO** until Meta App Review and legal URLs are completed.

---

## 2. Frontend Architecture (Next.js App Router)

- **Rendering Model (`NFR-PERF-02`):**
  - Next.js App Router with **Server Components by default** for layout shells, auth-guarded route wrappers, and initial data loading.
  - **Client Components (`"use client"`)** strictly isolated to interactive charts (`Recharts` lazy-loaded via `next/dynamic`), upload dropzones, forms, filters, and AI Reel Studio workspaces.
- **State Management Split (`BP-S12`):**
  - **TanStack Query:** Server state, background polling for Celery job statuses (`data_import_jobs`, async AI jobs), cache invalidation, and request deduplication.
  - **Zustand:** Minimal ephemeral client UI state (sidebar collapse, active filters, selected Reel draft workspace state). *No auth secrets or server data duplicated in Zustand.*
- **Visual Identity & Accessibility (`DD-001`, `DESIGN_SYSTEM.md`):**
  - **Light Mode only** in MVP (no theme toggle); semantic CSS variables (`--cm-bg-canvas`, `--cm-bg-surface`, `--cm-bg-card`, etc.) defined globally in `app/globals.css` for future Dark Mode readiness.
  - `Geist` (headings/UI) + `Inter` (body + `tabular-nums` for KPIs) loaded via `next/font`.
  - Selective gradient tokens (`#833AB4 → #E1306C → #F77737`) applied exclusively to primary CTAs, key highlights, brand identity elements, and active navigation states.
- **Route Groups (`MVP_SCOPE.md`, `AD-011`):**
  - `(public)`: `/` (Landing), `/login` (`"Continue with Instagram"` sole CTA), `/data-deletion` (Meta deletion status lookup) *(removed: `/signup`, `/verify-email`, `/reset-password`)*
  - `(creator)`: `/dashboard`, `/instagram-connect`, `/profile-intelligence`, `/content-analytics`, `/audience-insights`, `/growth-strategy`, `/reel-studio`, `/mcp-integrations`, `/settings`
  - `(admin)`: `/admin`
  - *(Deferred to Phase 11: `/discovery`, `/calendar`)*
- **Mandatory UI States:** Every data route implements Loading skeletons, Empty states (CTA to Upload CSV/JSON, Connect Instagram, or view labeled Demo), Error boundaries, and persistent Provenance Badges (`Demo`, `Uploaded`, `Live Meta API`).

---

## 3. Backend Architecture (FastAPI Modular Monolith)

- **Layered Module Internal Structure (`BP-S18`):**
  - `api/` (FastAPI routers, Pydantic request/response schemas, dependency-injected auth & rate limiters)
  - `services/` (business rules, provenance checks, formula validation)
  - `repositories/` (SQLAlchemy async queries strictly scoped by `owner_user_id` where applicable)
  - `models/` (SQLAlchemy ORM models matching `DATABASE_SCHEMA.md`)
  - `integrations/` (isolated HTTPX clients for Meta `www.instagram.com` / `api.instagram.com` / `graph.instagram.com`, Gemini, OpenAI, S3)
  - `analytics/` (Pandas/NumPy deterministic calculations with explicit `Unavailable` guards per `AC-PERF-01`)
  - `ai/` (provider abstraction + Pydantic structured output parsers)
  - `workers/` (Celery task definitions wrapping service-layer calls)
- **Dependency Rules:** Routers never execute raw SQL or call external APIs directly; `mcp_server` (Phase 9) delegates to `services/` rather than duplicating logic (`BP-S11`).

---

## 4. AI Provider Abstraction (`PD-005`, `FR-AI-01`–`04`)

Per `Approved Decision #5`, AI capabilities (`Module 7: AI Growth Strategy` and `Module 8: AI Reel Studio v1`) never couple directly to Gemini or OpenAI SDK specifics.

```text
[AI Growth Strategy / Reel Studio Service]
        │  (Prompt Context + Pydantic Output Schema)
        ▼
[BaseAIProvider Interface]  ──► generate_structured(prompt, schema, config) -> AIResult
   ├── GeminiProvider       (Google Gemini API adapter via httpx/official SDK)
   └── OpenAIProvider       (OpenAI API adapter via httpx/official SDK)
        │
        ▼
[AIExecutionLogger] ──► Persists provider, model, input/output tokens, estimated_cost_usd, latency_ms, status
```

- **Configurable Selection & Fallback:** Controlled via environment/admin configuration (`AI_PRIMARY_PROVIDER=gemini|openai`, `AI_FALLBACK_PROVIDER=...`, model IDs, timeouts, max retries).
- **Structured Output Enforcement (`BP-S9`):** Every response is validated against a strict Pydantic schema (`GrowthStrategyOutput`, `ReelStudioOutput`). On validation failure, the abstraction performs bounded retry / configured fallback—never persisting malformed text as structured JSON (`AC-AI-03`).
- **Usage & Cost Telemetry (`FR-AI-04`):** Tracks per-request and per-user token usage, latency, and estimated USD cost (persisted in `ai_recommendations`, `content_ideas`, and `ai_usage_logs`) so primary/fallback provider selection can be empirically benchmarked later. Subscription billing remains deferred (`PD-005`).

---

## 5. Background Jobs & Queue Architecture (Redis + Celery)

Long-running operations (`FR-DATA-02`, `FR-AI-03`, `FR-IG-05`) execute asynchronously via **Celery** backed by **Redis** so FastAPI HTTP handlers remain non-blocking (`NFR-PERF-03`):

| Queue | Task Examples | Concurrency / Rate Strategy | Retry & Idempotency Rules |
| :--- | :--- | :--- | :--- |
| `ingestion` | Parse/validate CSV or JSON, scrub PII, write `media` & `media_insights` (`user_upload`) | Bounded memory chunking; max upload size enforcement | Idempotent per `data_import_jobs.id`; transition `queued → processing → completed/failed` with row-level error summary |
| `analytics` | Run Profile Intelligence, Content Analyzer & Performance Analytics (`analysis_reports`) | CPU-bound Pandas/NumPy worker pool | Re-computable snapshot per `creator_profile_id` + `source_scope` |
| `ai_jobs` | Generate `ai_recommendations` (Strategy) & `content_ideas` (Reel Studio) | Rate-limited to respect Gemini/OpenAI quotas | Exponential backoff on `429`/`5xx`; fallback provider trigger; log failure without corrupting DB |
| `meta_sync` | Fetch IG profile, media, insights, demographics; proactive token refresh (`meta_api`) | Per-account lock + respect Meta **200 calls/hr/token** BUC header (`X-Business-Use-Case-Usage`) | Pause/backoff on Meta `429`; mark `social_accounts.connection_status = expired` on `401`/revoked token |

- **Job Status Pattern:** FastAPI returns `202 Accepted` with `job_id` + status URL; frontend polls `/api/v1/jobs/{job_id}` via TanStack Query until `completed` or `failed`.
- **Failure Visibility:** Failed tasks exceeding `max_retries` route to a dead-letter/failed state visible in the **Admin Dashboard** (`FR-ADM-03`) and reported to **Sentry**.
