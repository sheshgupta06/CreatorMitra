# CreatorMitra — MVP Scope Definition

**Document ID:** `CM-PROD-002`  
**Phase:** Phase 0 — Documentation Foundation  
**Primary Reference:** [`CreatorMitra_Blueprint.pdf`](./CreatorMitra_Blueprint.pdf) (Sections 3, 4, 5, 6, 10, 11, 21) & Phase 0 Approved Decisions  
**Status:** Baseline Draft (Phase 0)

---

## 1. Strategic MVP Positioning

Per `Approved Decision #1`, CreatorMitra follows a **Creator-First MVP** strategy across Blueprint Phases **1–9**, deferring multi-role marketplace/planning expansion to **Phase 11** and custom ML training to **Phase 10**.

---

## 2. Scope Classification Matrix

### 2.1 In-Scope for Creator-First MVP (Phases 1–9)

| Module / Capability | Blueprint Ref | MVP Phase | MVP Boundaries & Notes |
| :--- | :--- | :--- | :--- |
| **Research & Dataset Validation** | `BP-S7`, `BP-S21` | Phase 1 | 13-point audit, license verification, data dictionary; no unverified data ingested. |
| **Project Foundation & Modular Monolith** | `BP-S12`, `BP-S18`, `BP-S21` | Phase 2 | Next.js App Router + FastAPI + PostgreSQL + Redis/Celery + AWS S3 + Docker + CI. |
| **Platform Authentication & RBAC** | `AD-011`, `BP-S5`, `BP-S21` | Phase 3 (`3-AUTH`) | **"Continue with Instagram"** exclusive auth via Meta Instagram API with Instagram Login (Professional `Creator` & `Business` accounts only); FastAPI `user_sessions` HttpOnly cookies strictly separate from encrypted `oauth_tokens`; disconnect, deauthorize, and data-deletion callbacks; `Creator` & `Admin` roles only (zero email/password or Google auth). |
| **Data Collection & Provenance Engine** | `BP-S6`, `BP-S14`, `BP-S21` | Phase 4 | CSV/JSON ingestion, validation, cleaning, historical snapshots, provider adapter architecture, strict provenance (`meta_api`, `public_dataset`, `paid_provider`, `user_upload`, `synthetic_demo`). *Video file ingestion deferred.* |
| **Module 1 — Dashboard** | `BP-S4 Mod 1`, `BP-S21` | Phase 5 | Central Creator KPIs, trends, top Reels, recent activity, AI recommendations; explicit Demo vs. Real data separation. |
| **Module 3 — Profile Intelligence** | `BP-S4 Mod 3`, `BP-S21` | Phase 5 | Username/bio analysis, niche detection, positioning, category, content identity, optimization tips, strengths/weaknesses. |
| **Module 4 — Content Analyzer** | `BP-S4 Mod 4`, `BP-S21` | Phase 5 | Caption/hashtag analysis, topic classification, format ID, posting frequency, hook ID, CTA analysis, pattern ID. *(Reel duration only where available in metadata.)* |
| **Module 5 — Performance Analytics** | `BP-S4 Mod 5`, `BP-S8`, `BP-S21` | Phase 5 | Views/plays, reach, likes, comments, shares, saves, interactions, average views, engagement rate, save rate, historical trends, top content—computed **only** when required fields exist. |
| **Module 7 — AI Growth Strategy** | `BP-S4 Mod 7`, `BP-S9`, `BP-S21` | Phase 6 | Content gap analysis, best topics, improvement suggestions, consistency, format advice, niche strategy, growth plan, weekly recommendations via configurable Gemini/OpenAI abstraction + usage/cost tracking. |
| **Module 2 — Instagram Connect & Lifecycle** *(Auth in P3; Sync Gated in P7)* | `BP-S4 Mod 2`, `BP-S5B`, `BP-S21` | Phase 3 & Phase 7 | Phase 3 (`3-AUTH`): Instagram OAuth login, Redis `state` + `cm_oauth_state` validation, encrypted `oauth_tokens`, status/reconnect/disconnect/deauthorize/data-deletion (Development Mode Tester allowlist). Phase 7: automated `meta_sync` worker & token refresh. **Live public multi-user onboarding & Insights sync gated by Meta App Review (`Advanced Access`) & granted permissions.** |
| **Module 6 — Audience Insights** *(Gated)* | `BP-S4 Mod 6`, `BP-S6B`, `BP-S21` | Phase 7 | Age, gender, country, city, activity times, engagement patterns—displayed **strictly** where Meta permissions, account eligibility, and supported metrics allow. |
| **Module 8 — AI Reel Studio (v1)** | `BP-S4 Mod 8`, `BP-S9`, `BP-S21` | Phase 8 | **Text & metadata-based** Reel ideas, hooks, scripts, captions, hashtags, CTAs, voiceover instructions, format ideas personalized to creator niche/analysis (`Approved Decision #4`). |
| **Module 11 — MCP Integration** | `BP-S11`, `BP-S21` | Phase 9 | Python MCP SDK, Streamable HTTP, per-user auth & context isolation, 12 Creator tools, audit logs, MCP Inspector tested. |
| **Module 12 — Admin & Data Management** | `BP-S4 Mod 12`, `BP-S3C` | Phases 3–9 | User/role management (`Creator`/`Admin`), data-source & import job tracking, background job/API error monitoring, system & MCP audit logs. |

---

### 2.2 Explicitly Deferred (Not in MVP)

| Item | Blueprint Ref | Target Phase | Reason / Decision Source |
| :--- | :--- | :--- | :--- |
| **Brand / Marketer User Role** | `BP-S3B` | Phase 11 | `Approved Decision #1` — Creator-first MVP. |
| **Module 10 — Creator Discovery** | `BP-S4 Mod 10`, `BP-S21` | Phase 11 | `Approved Decision #1` & Blueprint Phase 11 roadmap alignment. |
| **Module 9 — Content Calendar** | `BP-S4 Mod 9`, `BP-S21` | Phase 11 | `Approved Decision #1` & Blueprint Phase 11 roadmap alignment. |
| **FFmpeg / Whisper Video Transcription (`video_analysis`)** | `BP-S12`, `BP-S14`, `BP-S21` | Post-v1 (Separately Validated) | `Approved Decision #4` — Defer video transcription until separately validated for storage/compute/rights. |
| **Subscription Billing & Payment Gateway** | *(Implied by SaaS)* | Post-MVP | `Approved Decision #5` — Defer billing, retain usage & cost tracking. |
| **Custom ML Model Training & Predictions** | `BP-S10`, `BP-S21` | Phase 10 | `BP-S24 #9` — Requires sufficient verified historical data first. |
| **Growth Feedback Engine, Advanced Analytics, Competitor Research** | `BP-S4 Future`, `BP-S21` | Phase 11 | Blueprint Phase 11 roadmap. |

---

### 2.3 Explicitly Out of Scope (Blueprint Future Features — `BP-S4`, `BP-S11`)

- AI video generation (`BP-S4`)
- Automatic Reel publishing (`BP-S4`, `BP-S4 Mod 9`, `publish_instagram_reel` future MCP tool)
- Comment management / automated replies (`BP-S4`, `reply_to_comment` future MCP tool)
- Brand campaign matching & creator collaboration recommendations (`BP-S4`)
- YouTube and other non-Instagram platform integrations (`BP-S4`)
- Future MCP tools (`publish_instagram_reel`, `reply_to_comment`, `get_audience_insights`, `compare_content_performance` — `BP-S11`)

---

## 3. MVP UI Page Scope (`BP-S15`)

Of the main pages planned for MVP (`BP-S15` adjusted for `AD-011`):
- **Included in MVP (11 active routes + Data Deletion status):** Landing Page, Login (`Continue with Instagram` only), Data Deletion Status Page, Creator Dashboard, Instagram Connect & Lifecycle, Profile Intelligence, Content Analytics, Audience Insights *(permission-gated states)*, AI Growth Strategy, AI Reel Studio, MCP Integrations, Settings, Admin Dashboard. *(Standalone Signup, Email Verification, Forgot/Reset Password, and Google OAuth flows removed per `AD-011`.)*
- **Deferred to Phase 11 (2 pages):** Creator Discovery, Content Calendar.

---

## 4. Database Entities & MVP Readiness

Per `BP-S14` + `AD-009` + `AD-011` + `AD-012` (managed PostgreSQL on Supabase, `public` schema via SQLAlchemy + Alembic):
- **Active in MVP (Phases 2–9):** `users`, `user_roles`, `user_sessions`, `social_accounts`, `oauth_tokens`, `creator_profiles`, `media`, `media_insights`, `media_performance_history`, `audience_insights`, `analysis_reports`, `ai_recommendations`, `content_ideas`, `ai_usage_logs`, `data_sources`, `data_import_jobs`, `mcp_audit_logs`.
- **Schema/Stub Reserved or Deferred:**
  - `video_analysis` — Deferred with FFmpeg/Whisper (`Approved Decision #4`).
  - `content_calendar` — Deferred to Phase 11 (`Approved Decision #1`).
  - `model_registry`, `model_predictions` — Reserved/Phase 10 ML Integration (`BP-S10`).

---

## 5. Unresolved Scope Questions (Tracked for Later Decision)

- **`UD-01` MVP Public Release Gate:** Will the Creator-First MVP (Phases 1–9) be launched externally under Phase 12 production controls before Phases 10–11, or only internal/beta until Phase 12 completes?
- **`UD-02` Meta App Review Timing & Tier:** Which exact Meta permissions/scopes will be targeted for Phase 7 Development vs. Production App Review? (Must be answered in Phase 7 via official Meta documentation, without guessing capabilities.)
- **`UD-03` Paid Data Providers:** Whether any paid providers listed in `BP-S7` (`Bright Data`, `Apify`, `Modash`, etc.) are needed during Phase 1/4, subject to license/ToS verification.
