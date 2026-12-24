# CreatorMitra — Master Roadmap

**Document ID:** `CM-PM-002`  
**Phase:** Phase 0 — Documentation Foundation  
**Primary Reference:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Section 21 & Section 26)  
**Status:** Baseline Draft (Phase 0)

---

## 1. Phase Numbering Policy

Per `Approved Decision #3`:
- **Phase 0 (Pre-Phase 1)** covers the **Documentation Foundation** (current phase).
- All **12 original development phases** from Blueprint Section 21 are preserved with their exact numbering and core scope.
- **Original Phase 1** remains **Research & Dataset Validation**.

---

## 2. Roadmap Overview & Release Grouping

| Stage | Phases | Target Focus |
| :--- | :--- | :--- |
| **Pre-Phase 1** | **Phase 0** | Documentation Foundation (10 baseline product & governance docs + consistency audit) |
| **Creator-First MVP (Core Web + Intelligence)** | **Phases 1–8** | Dataset validation, foundation, auth, ingestion, analytics engine, AI strategy (configurable Gemini/OpenAI), Meta OAuth/API (gated by Meta review), AI Reel Studio v1 (text/metadata) |
| **Creator-First MVP (Agentic Extension)** | **Phase 9** | CreatorMitra MCP Server exposing authorized Creator tools via Streamable HTTP |
| **Post-MVP Expansion & Production** | **Phases 10–12** | Custom ML integration (after sufficient data), Deferred modules (Brand/Marketer, Creator Discovery, Content Calendar), Full production hardening & launch |

> **Note on Production Launch (Phase 12):** Security, functional, integration, and performance verification gates apply before any external production release—including a Creator-First MVP launch if released prior to Phases 10–11 (see `UD-01`).

---

## 3. Detailed Phase Breakdown

### Phase 0 — Documentation Foundation (Pre-Phase 1)
- **Status:** In Progress
- **Scope:** Inspect workspace, analyze [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf), resolve initial scope/structure decisions, produce and audit 10 foundational product & PM documents.
- **Deliverables:** `PRODUCT_VISION.md`, `PRODUCT_CHARTER.md`, `PRD.md`, `MVP_SCOPE.md`, `USER_PERSONAS.md`, `USER_STORIES.md`, `USER_FLOWS.md`, `ACCEPTANCE_CRITERIA.md`, `MASTER_ROADMAP.md`, `RISK_REGISTER.md`.
- **Exit Gate:** Documentation consistency audit passed and explicitly approved by human owner.

---

### Phase 1 — Research & Dataset Validation *(Blueprint Original Phase 1)*
- **Tasks (`BP-S7`, `BP-S21`, `BP-S26`):** Download/acquire shortlisted datasets, verify original sources, inspect CSV/JSON structure, verify actual record counts, identify columns, inspect 20 sample records per dataset, check missing values and duplicates, identify date ranges and freshness, check available metrics and niche diversity, verify licenses and commercial-use rights, prepare data dictionary, and establish test Instagram account setup plan.
- **Engineering Docs Prepared:** `DATA_SOURCE_AUDIT.md`, `DATA_DICTIONARY.md` in `docs/02-research/`.
- **Deliverable:** Verified Dataset Audit.
- **Dependencies:** Phase 0 approval; access to shortlisted Kaggle/GitHub/public datasets.

---

### Phase 2 — Project Foundation *(Blueprint Original Phase 2)*
- **Tasks (`BP-S18`, `BP-S21`, `BP-S22`):** Finalize architecture/schema/API/security/performance/responsive specs (`docs/03-architecture/`, `docs/04-engineering/`, `docs/05-design/`, `docs/06-deployment/`), then scaffold Next.js App Router frontend, FastAPI modular monolith backend, PostgreSQL, SQLAlchemy, Alembic migrations, Redis, Celery, Docker, `.env.example`, CI checks, and GitHub baseline.
- **Deliverable:** Working Project Foundation.
- **Dependencies:** Phase 1 Dataset Audit; architecture & schema design approval (`BP-S26 Steps 3–7`).

---

### Phase 3 — Authentication (`Phase 3-AUTH` — Instagram Login Exclusive, `AD-011`) *(Blueprint Original Phase 3)*
- **Tasks (`AD-011`, `BP-S5`, `BP-S17`, `BP-S21`):** Instagram-only authentication (**"Continue with Instagram"**) via Meta's official Instagram Login OAuth (`instagram_business_basic`, `instagram_business_manage_insights`) for Professional (`Creator` and `Business`) accounts; Redis `state` + `cm_oauth_state` Login-CSRF validation; first-time user provisioning vs returning login identity mapping; encrypted `oauth_tokens` vault; custom FastAPI application session cookies (`user_sessions` refresh rotation, strictly separate from Meta tokens); logout, disconnect, Meta `signed_request` deauthorization & data-deletion callbacks; RBAC (`Creator` and `Admin` in MVP; `Brand` deferred to Phase 11). *(Email/password signup/login, password reset, and Google OAuth removed per `AD-011`.)*
- **Deliverable:** Secure Instagram-Exclusive Authentication & App Session System *(tested in Meta Development Mode with Tester accounts + mocked Meta HTTP transport)*.
- **Dependencies:** Phase 2 / 3.1 foundation; Supabase PostgreSQL config (`AD-012`); Meta App Review (Advanced Access) required later for external public onboarding.

---

### Phase 4 — Data Collection Engine *(Blueprint Original Phase 4)*
- **Tasks (`BP-S6`, `BP-S14`, `BP-S21`):** CSV ingestion, JSON ingestion, schema/data validation, cleaning, record-level source/provenance tracking (`meta_api`, `public_dataset`, `paid_provider`, `user_upload`, `synthetic_demo`), historical snapshots, provider adapter architecture, `data_sources` and `data_import_jobs` tracking.
- **MVP Boundary Note:** Video file ingestion + FFmpeg/Whisper pipeline is **deferred** per `Approved Decision #4`.
- **Deliverable:** Common Data Ingestion Pipeline.
- **Dependencies:** Phase 1 validated schemas, Phase 2 DB/Celery, Phase 3 auth.

---

### Phase 5 — Creator Intelligence Engine *(Blueprint Original Phase 5)*
- **Tasks (`BP-S4 Mod 1,3,4,5`, `BP-S8`, `BP-S21`):** Profile analysis, niche detection, content/caption/hashtag/hook/CTA analysis, topic categorization, rule-based performance & engagement calculations (only when required metrics exist), historical comparisons, report generation, and Creator Dashboard UI (clearly distinguishing demo vs. connected/uploaded data).
- **Deliverable:** Creator Intelligence Engine v1.
- **Dependencies:** Phase 4 data pipeline.

---

### Phase 6 — AI Recommendation Engine *(Blueprint Original Phase 6)*
- **Tasks (`BP-S4 Mod 7`, `BP-S9`, `BP-S21`, `Approved Decision #5`):** Configurable AI provider abstraction supporting **Gemini API** and **OpenAI API** (no hardcoded single-provider logic), content gap analysis, AI interpretation of analytics reports, personalized growth strategy & weekly recommendations, structured JSON output storage (`ai_recommendations`), usage/cost tracking, and error/fallback handling.
- **Deliverable:** AI Growth Strategy Engine.
- **Dependencies:** Phase 5 analysis reports.

---

### Phase 7 — Instagram Data Sync, Insights & App Review *(Blueprint Original Phase 7)*
- **Tasks (`BP-S4 Mod 2,6`, `BP-S5B`, `BP-S6B`, `BP-S21`, `AD-008`, `AD-011`):** Automated `meta_sync` Celery worker leveraging the `Phase 3-AUTH` encrypted token vault (`oauth_tokens`), proactive ~60-day token refresh, rate-limited (`200 calls/user/hour`) profile & media fetching, permitted Insights ingestion (`views`, never deprecated `impressions`/`plays`), `Module 6` Audience Insights (strictly gated on `instagram_business_manage_insights` permission + Professional `>= 100` follower eligibility), and **Meta App Review / Advanced Access** + Business Verification for external public Creator onboarding.
- **Deliverable:** Authorized Live Instagram Data Sync & Audience Insights Integration.
- **External Gate:** Live production access and Insights reads for external users remain strictly contingent on Meta App Review (`Advanced Access`), granted permissions, and business verification where required (`BP-S5B`, `RSK-01`).

---

### Phase 8 — AI Reel Studio *(Blueprint Original Phase 8)*
- **Tasks (`BP-S4 Mod 8`, `BP-S9`, `BP-S21`, `Approved Decision #4`):** Text and metadata-based Reel idea generator, hook generator, script generator, caption generator, hashtag suggestions, CTA generator, voiceover instructions, and format suggestions personalized to creator niche & analysis reports (`content_ideas`).
- **Deferred Sub-Scope:** FFmpeg/Whisper video/audio transcription (`video_analysis`) is deferred until separately validated (`Approved Decision #4`).
- **Deliverable:** AI Reel Studio (v1 — Text & Metadata).
- **Dependencies:** Phase 5 & Phase 6 (and Phase 7 for live-connected creator context).

---

### Phase 9 — MCP Server *(Blueprint Original Phase 9)*
- **Tasks (`BP-S11`, `BP-S17`, `BP-S21`):** Official Python MCP SDK setup, Streamable HTTP transport, authentication, per-user context isolation, tool-level authorization, implementation of the 12 Creator-scoped MCP tools wrapping FastAPI services, input validation, audit logging (`mcp_audit_logs`), and MCP Inspector verification.
- **Deliverable:** CreatorMitra MCP Server.
- **Dependencies:** Phases 3, 5, 6, 7, 8 backend services.

---

### Phase 10 — ML Integration *(Blueprint Original Phase 10 — Post-MVP)*
- **Tasks (`BP-S10`, `BP-S21`):** Training dataset creation (once sufficient representative historical data exists), feature engineering, model experiments (Views/Engagement prediction, Content classification, Topic clustering, Recommendations, Best posting time, Anomaly detection), time-based evaluation (`MAE`, `RMSE`, `R²`, `Precision`, `Recall`, `F1-score`), `model_registry`, prediction API (`model_predictions`), and production monitoring.
- **Deliverable:** First Evaluated ML Model.
- **Dependencies:** Sufficient verified historical data; quantitative readiness threshold (see `UD-05`).

---

### Phase 11 — Advanced Features *(Blueprint Original Phase 11 — Post-MVP)*
- **Tasks (`BP-S3B`, `BP-S4 Mod 9–10`, `BP-S21`, `Approved Decision #1`):**
  - Enable **Brand / Marketer** user role & permissions.
  - **Module 10 — Creator Discovery** (niche search, category, permitted public metrics, creator comparison, recommendations).
  - **Module 9 — Content Calendar** (weekly/monthly planning, Draft/Planned/Published statuses, reminders; auto-publishing only if separately scoped and Meta-permitted).
  - Growth Feedback Engine, Advanced Analytics, Competitor Research, and additional integrations (per Blueprint Future Features evaluation).
- **Deliverable:** Expanded CreatorMitra Platform.

---

### Phase 12 — Production Launch *(Blueprint Original Phase 12)*
- **Tasks (`BP-S16`, `BP-S17`, `BP-S19`, `BP-S20`, `BP-S23`, `BP-S21`):** Security testing, functional & integration testing, load testing, Core Web Vitals optimization (`Lighthouse`/`PageSpeed`), production AWS (EC2/ECS, RDS, Redis, S3) & Vercel deployment, GitHub Actions CI/CD, Sentry monitoring, automated backup & recovery verification, legal compliance artifacts (Privacy Policy, Terms, Data Deletion).
- **Deliverable:** Production-Ready CreatorMitra.

---

## 4. Blueprint Immediate Sequence Alignment (`BP-S26`)

| Blueprint Step (`BP-S26`) | Mapped Roadmap Phase |
| :--- | :--- |
| Pre-Step: Product & PM Documentation Foundation | **Phase 0** |
| Step 1: Complete Dataset Audit | **Phase 1** |
| Step 2: Finalize Product Requirements | **Phase 0 / Phase 1 gate** |
| Steps 3–7: Architecture, DB Schema, API Contracts, Meta Feasibility Check, Security/Perf/Responsive Docs | **Phase 2 prep & Phase 7 prep** |
| Step 8: Project Foundation Setup | **Phase 2** |
| Step 9: Creator Intelligence Engine v1 | **Phase 5** (via Phases 3–4) |
| Step 10: Tested Incremental Modules | **Phases 6–12** |
