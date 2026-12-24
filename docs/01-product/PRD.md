# CreatorMitra — Product Requirements Document (PRD)

**Document ID:** `CM-PROD-003`  
**Phase:** Phase 0 — Documentation Foundation  
**Primary Reference:** [`CreatorMitra_Blueprint.pdf`](./CreatorMitra_Blueprint.pdf)  
**Status:** Baseline Draft (Phase 0)

---

## 1. Document Purpose & Conventions

This PRD specifies the complete functional and non-functional requirements extracted from [`CreatorMitra_Blueprint.pdf`](./CreatorMitra_Blueprint.pdf) and updated per Phase 0 Approved Decisions.

- **Priority / Scope Tags:**
  - `MVP-Core` (Phases 1–8)
  - `MVP-Meta-Gated` (Phase 7 — subject to verified Meta permissions & App Review)
  - `MVP-MCP` (Phase 9)
  - `Deferred-P10` / `Deferred-P11` (Post-MVP Blueprint Phases 10–11)
- **Status Tags:** `Confirmed (BP)` | `Approved (P0)` | `Pending Verification`

---

## 2. Functional Requirements

### 2.1 Platform Authentication & RBAC (`AD-011`, `BP-S17`, Phase 3-AUTH)

> **Authentication Mandate (`AD-011`):** **"Continue with Instagram"** (Meta official Instagram API with Instagram Login, supporting **Professional `Creator` and `Business` accounts** only) is the **sole** user-facing signup and login mechanism. Email/password auth, email verification, password reset, and Google OAuth are removed. Application sessions (`user_sessions`, HttpOnly cookies) remain strictly separate from upstream Meta OAuth tokens (`oauth_tokens`).

| ID | Requirement | Module / Area | Priority | Source |
| :--- | :--- | :--- | :--- | :--- |
| `FR-AUTH-01` | First-time users sign up and returning users sign in exclusively via **"Continue with Instagram"** (Meta Instagram Login OAuth); first-time authorization creates a `Creator` account mapped to verified `(platform, ig_user_id)` after confirming Professional (`Creator`/`Business`) eligibility. *(Replaces email/password signup & verification per `AD-011`.)* | Auth | `MVP-Core` | `AD-011` (`Approved`) |
| `FR-AUTH-02` | Email/Password login and "Continue with Google" OAuth are permanently removed; **Personal** Instagram accounts are rejected cleanly with guidance to switch to a free Professional (`Creator` or `Business`) account. | Auth | `MVP-Core` | `AD-011` (`Approved`) |
| `FR-AUTH-03` | Forgot/Reset Password flows are permanently removed; revoked/expired account access is recovered exclusively by re-authorizing via **"Continue with Instagram"**. | Auth | `MVP-Core` | `AD-011` (`Approved`) |
| `FR-AUTH-04` | The platform manages custom FastAPI application sessions (`cm_access_token` JWT + rotating SHA-256 `cm_refresh_token` in `user_sessions` via HttpOnly cookies) strictly separately from encrypted Meta OAuth tokens (`oauth_tokens`); `META_APP_SECRET` and Instagram access tokens are never exposed to the frontend. | Auth | `MVP-Core` | `BP-S5`, `AD-009`, `AD-011` (`Approved`) |
| `FR-AUTH-05` | Enforce role-based access control (`RBAC`) supporting `Creator` and `Admin` in MVP; `Brand / Marketer` role is deferred to Phase 11. | Auth / RBAC | `MVP-Core` | `BP-S3`, `BP-S5A`, `Approved #1` |
| `FR-AUTH-06` | Enforce user-wise data ownership so creators can only access their own connected accounts, uploads, analyses, and generated content. | Auth / Isolation | `MVP-Core` | `BP-S14`, `BP-S17` (`Confirmed`) |

---

### 2.2 Data Ingestion, Dual Pipelines & Provenance (`BP-S6`, `BP-S7`, `BP-S14`, Phases 1 & 4)

| ID | Requirement | Module / Area | Priority | Source |
| :--- | :--- | :--- | :--- | :--- |
| `FR-DATA-01` | Maintain two strictly separated data pipelines: **(A) Public Creator Research** and **(B) Connected Creator Analytics**. | Data Engine | `MVP-Core` | `BP-S6` (`Confirmed`) |
| `FR-DATA-02` | Support CSV and JSON ingestion with schema validation, data cleaning, and `data_import_jobs` status/error tracking. | Data Engine | `MVP-Core` | `BP-S7`, `BP-S21 P4` (`Confirmed`) |
| `FR-DATA-03` | Support user-uploaded CSV/JSON creator/post exports (`user_upload`) for analysis even before or alongside live Instagram OAuth. | Data Engine | `MVP-Core` | `BP-S7`, `BP-S10` (`Confirmed`) |
| `FR-DATA-04` | Implement a provider adapter architecture for ingesting verified research datasets (`public_dataset`) and any future vetted providers (`paid_provider`). | Data Engine | `MVP-Core` | `BP-S7`, `BP-S21 P4` (`Confirmed`) |
| `FR-DATA-05` | Persist mandatory record-level provenance metadata on every data record: `source_type` (`meta_api`, `public_dataset`, `paid_provider`, `user_upload`, `synthetic_demo`), `collected_at`, `source_id`, `license_reference`, and data freshness. | Data Engine | `MVP-Core` | `BP-S14` (`Confirmed`) |
| `FR-DATA-06` | Capture date-wise performance snapshots (`media_performance_history`) to track longitudinal growth and historical comparisons. | Data Engine | `MVP-Core` | `BP-S6B`, `BP-S14` (`Confirmed`) |
| `FR-DATA-07` | Prevent public likes/comments from ever being stored or displayed as private reach-based Insights. | Data Engine | `MVP-Core` | `BP-S6` (`Confirmed`) |
| `FR-DATA-08` | User-uploaded video ingestion and FFmpeg/Whisper transcription (`video_analysis`) are deferred until separately validated. | Video Pipeline | `Deferred-Post-v1` | `Approved #4` |

---

### 2.3 Module 1 — Dashboard (`BP-S4 Mod 1`, Phase 5)

| ID | Requirement | Module / Area | Priority | Source |
| :--- | :--- | :--- | :--- | :--- |
| `FR-DASH-01` | Display creator overview KPIs: total followers, total views, account reach, engagement rate, recent post performance, follower growth trends, top-performing Reels, recent activity, and AI growth recommendations (showing only metrics backed by available data). | Mod 1: Dashboard | `MVP-Core` | `BP-S4 Mod 1`, `BP-S8` (`Confirmed`) |
| `FR-DASH-02` | Visually and explicitly distinguish `synthetic_demo` / sample data, `user_upload` / public data, and live connected `meta_api` data on the Dashboard. | Mod 1: Dashboard | `MVP-Core` | `BP-S4 Mod 1`, `BP-S15`, `BP-S20 #4` (`Confirmed`) |
| `FR-DASH-03` | Provide explicit loading, empty (no connected/uploaded data), and error states. | Mod 1: Dashboard | `MVP-Core` | `BP-S15`, `BP-S20 #9` (`Confirmed`) |

---

### 2.4 Module 2 — Instagram Connect & Lifecycle (`BP-S4 Mod 2`, `BP-S5B`, Phase 3-AUTH & Phase 7)

> **Phase Split (`AD-011`):** **Phase 3-AUTH** implements Instagram OAuth authentication, encrypted token storage, refresh/expiry handling, account disconnect, Meta Deauthorization, and Data Deletion callbacks (testing in **Meta Development Mode** with Tester accounts). **Phase 7 (`MVP-Meta-Gated`)** adds automated profile/media/Insights synchronization (`meta_sync`) and Module 6 Audience Insights. Public onboarding requires **Meta App Review (Advanced Access)**; Insights metrics are never fetched or implied unless `instagram_business_manage_insights` permission and account eligibility are verified.

| ID | Requirement | Module / Area | Priority | Source |
| :--- | :--- | :--- | :--- | :--- |
| `FR-IG-01` | Implement official Meta Instagram Login OAuth authorization workflow (`www.instagram.com/oauth/authorize`) supporting initial login, returning-user login, and in-session reconnection, including single-use Redis `state` and `cm_oauth_state` Login-CSRF validation. | Mod 2: IG Connect | `MVP-Core` / `MVP-Meta-Gated` | `BP-S5B`, `AD-011` (`Approved`) |
| `FR-IG-02` | Exchange authorization code on the backend for short-lived and ~60-day long-lived tokens and store tokens encrypted at rest (`oauth_tokens`); never collect Instagram passwords or expose Meta tokens to frontend clients. | Mod 2: IG Connect | `MVP-Core` | `BP-S4 Mod 2`, `BP-S5B`, `AD-011` (`Confirmed`) |
| `FR-IG-03` | Display connected account details (`username`, `account_type`), granted permission status (`instagram_business_basic`, `instagram_business_manage_insights`), token expiry status, and data synchronization status (`social_accounts`). | Mod 2: IG Connect | `MVP-Core` / `MVP-Meta-Gated` | `BP-S4 Mod 2` (`Confirmed`) |
| `FR-IG-04` | Support account reconnect, proactive token refresh/expiry handling, explicit disconnect (revoking tokens & active app sessions), Meta `signed_request` deauthorization, and Meta/user data deletion workflows. | Mod 2: IG Connect | `MVP-Core` | `BP-S4 Mod 2`, `BP-S5B`, `AD-011` (`Confirmed`) |
| `FR-IG-05` | Fetch authorized creator profile, posts/Reels media, and permitted Insights strictly within verified Meta API permissions (`instagram_business_manage_insights` required for Insights) and Professional account eligibility rules (Phase 7). | Mod 2: IG Connect | `MVP-Meta-Gated` | `BP-S5B`, `BP-S6B` (`Pending Verification`) |

---

### 2.5 Module 3 — Profile Intelligence (`BP-S4 Mod 3`, Phase 5)

| ID | Requirement | Module / Area | Priority | Source |
| :--- | :--- | :--- | :--- | :--- |
| `FR-PROF-01` | Analyze creator username and bio to infer niche, profile positioning, category, and content identity (`creator_profiles`). | Mod 3: Profile Intel | `MVP-Core` | `BP-S4 Mod 3` (`Confirmed`) |
| `FR-PROF-02` | Generate structured profile optimization suggestions plus creator strengths and weaknesses derived from profile + content analysis. | Mod 3: Profile Intel | `MVP-Core` | `BP-S4 Mod 3` (`Confirmed`) |

---

### 2.6 Module 4 — Content Analyzer (`BP-S4 Mod 4`, `BP-S8`, Phase 5)

| ID | Requirement | Module / Area | Priority | Source |
| :--- | :--- | :--- | :--- | :--- |
| `FR-CONT-01` | Analyze posts and Reels for captions, hashtags, topic classification, content format (e.g., tutorial, talking-head, educational), posting frequency, and content patterns. | Mod 4: Content Analyzer | `MVP-Core` | `BP-S4 Mod 4`, `BP-S8` (`Confirmed`) |
| `FR-CONT-02` | Identify opening hooks and CTAs from available text/caption/metadata fields in MVP v1 (transcript-based hook analysis deferred with Whisper). | Mod 4: Content Analyzer | `MVP-Core` | `BP-S4 Mod 4`, `Approved #4` |
| `FR-CONT-03` | Include Reel duration analysis strictly where duration metadata is available in the ingested or permitted API payload. | Mod 4: Content Analyzer | `MVP-Core` | `BP-S4 Mod 4` (`Confirmed`) |

---

### 2.7 Module 5 — Performance Analytics (`BP-S4 Mod 5`, `BP-S8`, Phase 5)

| ID | Requirement | Module / Area | Priority | Source |
| :--- | :--- | :--- | :--- | :--- |
| `FR-PERF-01` | Compute and display available performance metrics (`views/plays`, `reach`, `likes`, `comments`, `shares`, `saves`, `interactions`, `average views`, `engagement rate`, `save rate`, historical performance, top-performing content). | Mod 5: Analytics | `MVP-Core` | `BP-S4 Mod 5` (`Confirmed`) |
| `FR-PERF-02` | Apply documented formulas when required fields are present: `Average Views = Total Views / Number of Reels`; `Engagement Rate by Reach = (Likes + Comments + Shares + Saves) / Reach * 100`; `Save Rate = Saves / Reach * 100`. | Mod 5: Analytics | `MVP-Core` | `BP-S8` (`Confirmed`) |
| `FR-PERF-03` | Omit or mark `N/A (Unavailable)` for any metric whose required source fields are missing or unpermitted—never fabricate or substitute metrics. | Mod 5: Analytics | `MVP-Core` | `BP-S4 Mod 5`, `BP-S6`, `BP-S8` (`Confirmed`) |
| `FR-PERF-04` | Attach calculation definition and source provenance to every reported metric. | Mod 5: Analytics | `MVP-Core` | `BP-S8` (`Confirmed`) |

---

### 2.8 Module 6 — Audience Insights (`BP-S4 Mod 6`, Phase 7)

| ID | Requirement | Module / Area | Priority | Source |
| :--- | :--- | :--- | :--- | :--- |
| `FR-AUD-01` | Store and display available audience demographics (age distribution, gender distribution, country, city) and audience activity/engagement patterns (`audience_insights`). | Mod 6: Audience | `MVP-Meta-Gated` | `BP-S4 Mod 6` (`Confirmed`) |
| `FR-AUD-02` | Gate availability dynamically on Meta permissions, Instagram account eligibility, and supported API metrics, displaying clear unavailability notices when unpermitted. | Mod 6: Audience | `MVP-Meta-Gated` | `BP-S4 Mod 6` (`Pending Verification`) |

---

### 2.9 Module 7 — AI Growth Strategy (`BP-S4 Mod 7`, `BP-S9`, Phase 6)

| ID | Requirement | Module / Area | Priority | Source |
| :--- | :--- | :--- | :--- | :--- |
| `FR-STRAT-01` | Perform content gap analysis, identify best-performing topics, analyze posting consistency, and recommend content formats based on `analysis_reports`. | Mod 7: AI Strategy | `MVP-Core` | `BP-S4 Mod 7`, `BP-S8` (`Confirmed`) |
| `FR-STRAT-02` | Generate personalized niche-based growth strategy, content improvement suggestions, and weekly content recommendations stored as structured JSON (`ai_recommendations`). | Mod 7: AI Strategy | `MVP-Core` | `BP-S4 Mod 7`, `BP-S9` (`Confirmed`) |
| `FR-STRAT-03` | Present recommendations explicitly as data-backed hypotheses tied to creator metrics, without viral growth promises. | Mod 7: AI Strategy | `MVP-Core` | `BP-S1` (`Confirmed`) |

---

### 2.10 Module 8 — AI Reel Studio (`BP-S4 Mod 8`, `BP-S9`, Phase 8)

| ID | Requirement | Module / Area | Priority | Source |
| :--- | :--- | :--- | :--- | :--- |
| `FR-REEL-01` | Provide an AI workspace generating personalized Reel ideas, opening hooks, scripts (e.g., 30–45s), captions, hashtag suggestions, CTAs, voiceover instructions, content format suggestions, and niche-specific ideas (`content_ideas`). | Mod 8: Reel Studio | `MVP-Core` | `BP-S4 Mod 8`, `BP-S9` (`Confirmed`) |
| `FR-REEL-02` | Ground all generated Reel outputs in the creator's actual niche, profile intelligence, and available performance/content analysis. | Mod 8: Reel Studio | `MVP-Core` | `BP-S4 Mod 8` (`Confirmed`) |
| `FR-REEL-03` | Store and return all generated outputs in validated structured format. | Mod 8: Reel Studio | `MVP-Core` | `BP-S9` (`Confirmed`) |
| `FR-REEL-04` | MVP v1 operates strictly on text and metadata inputs/context; FFmpeg/Whisper audio/video transcription is deferred (`Approved Decision #4`). | Mod 8: Reel Studio | `MVP-Core` | `Approved #4` |

---

### 2.11 AI Provider Abstraction & Usage Tracking (`BP-S9`, `BP-S12`, `Approved Decision #5`)

| ID | Requirement | Module / Area | Priority | Source |
| :--- | :--- | :--- | :--- | :--- |
| `FR-AI-01` | Implement a backend AI provider abstraction layer supporting both **Gemini API** and **OpenAI API** without hardcoding provider-specific logic in feature modules. | AI Engine | `MVP-Core` | `BP-S9`, `Approved #5` |
| `FR-AI-02` | Support configurable provider selection (primary/fallback via configuration) to enable empirical evaluation of cost, latency, reliability, and structured-output quality. | AI Engine | `MVP-Core` | `Approved #5` |
| `FR-AI-03` | Execute long-running AI analysis/generation jobs asynchronously via Celery workers so API requests do not block. | AI Engine | `MVP-Core` | `BP-S16`, `BP-S21 P6` (`Confirmed`) |
| `FR-AI-04` | Track per-request and per-user AI usage (provider, model, token counts, estimated cost, latency, status/errors) to inform future SaaS quotas and provider selection; subscription billing itself is deferred. | AI Engine | `MVP-Core` | `BP-S21 P6`, `Approved #5` |

---

### 2.12 Module 11 — MCP Integration (`BP-S11`, Phase 9)

| ID | Requirement | Module / Area | Priority | Source |
| :--- | :--- | :--- | :--- | :--- |
| `FR-MCP-01` | Implement CreatorMitra MCP Server using the **Official Python MCP SDK** with **Streamable HTTP** transport. | Mod 11: MCP | `MVP-MCP` | `BP-S11` (`Confirmed`) |
| `FR-MCP-02` | Expose the 12 authorized Creator tools wrapping FastAPI backend services: `get_instagram_profile`, `get_follower_count`, `get_instagram_media`, `get_reel_insights`, `get_account_insights`, `get_top_performing_posts`, `calculate_engagement_rate`, `analyze_instagram_niche`, `analyze_content_strategy`, `generate_reel_ideas`, `generate_reel_script`, `generate_caption_hashtags`. | Mod 11: MCP | `MVP-MCP` | `BP-S11` (`Confirmed`) |
| `FR-MCP-03` | Enforce per-user authentication, user context isolation, tool-level authorization, input validation, structured error handling, and audit logging (`mcp_audit_logs`). Prohibit any shared global Instagram token. | Mod 11: MCP | `MVP-MCP` | `BP-S11`, `BP-S17` (`Confirmed`) |
| `FR-MCP-04` | Provide an in-app MCP Integrations management/status page (`BP-S15 #13`). | Mod 11: MCP | `MVP-MCP` | `BP-S15` (`Confirmed`) |

---

### 2.13 Module 12 — Admin & Data Management (`BP-S3C`, `BP-S4 Mod 12`, Phases 3–9)

| ID | Requirement | Module / Area | Priority | Source |
| :--- | :--- | :--- | :--- | :--- |
| `FR-ADM-01` | Provide Admin Dashboard for user management and role assignment (`Creator`, `Admin`). | Mod 12: Admin | `MVP-Core` | `BP-S3C`, `BP-S4 Mod 12` (`Confirmed`) |
| `FR-ADM-02` | Manage registered `data_sources` (license reference, source type, freshness) and monitor `data_import_jobs`. | Mod 12: Admin | `MVP-Core` | `BP-S4 Mod 12`, `BP-S14` (`Confirmed`) |
| `FR-ADM-03` | Monitor background Celery jobs, external API error logs, system activity, and MCP/admin audit logs. | Mod 12: Admin | `MVP-Core` | `BP-S3C`, `BP-S4 Mod 12` (`Confirmed`) |
| `FR-ADM-04` | Manage platform configuration (including configurable AI provider settings). | Mod 12: Admin | `MVP-Core` | `BP-S3C`, `Approved #5` |

---

### 2.14 Deferred Modules (`BP-S4 Mod 9–10`, `BP-S10`, Phases 10–11)

| ID | Requirement Summary | Target Phase | Source |
| :--- | :--- | :--- | :--- |
| `FR-ML-01` | Custom ML models (`Views`, `Engagement`, `Classification`, `Clustering`, `Recommendations`, `Posting Time`, `Anomaly`) with `model_registry` and `model_predictions` once sufficient verified data exists. | `Deferred-P10` | `BP-S10`, `BP-S21 P10` |
| `FR-CAL-01` | Module 9 — Content Calendar (weekly/monthly planning, Draft/Planned/Published status, reminders; auto-publishing remains future scope). | `Deferred-P11` | `BP-S4 Mod 9`, `Approved #1` |
| `FR-DISC-01` | Module 10 — Creator Discovery & `Brand / Marketer` role (niche search, public metrics, creator comparison, recommendations). | `Deferred-P11` | `BP-S3B`, `BP-S4 Mod 10`, `Approved #1` |

---

## 3. Non-Functional Requirements (`BP-S15`, `BP-S16`, `BP-S17`, `BP-S19`, `BP-S20`)

| ID | Category | Requirement | Target / Rule | Source |
| :--- | :--- | :--- | :--- | :--- |
| `NFR-PERF-01` | Core Web Vitals | Production frontend must meet Core Web Vitals targets verified via Lighthouse/PageSpeed. | `LCP <= 2.5s`, `INP <= 200ms`, `CLS <= 0.1` | `BP-S16` |
| `NFR-PERF-02` | Frontend Architecture | Use Next.js App Router, Server Components by default, Client Components only when needed, `next/image`, lazy loading for heavy charts/editors, pagination, and deduplicated API requests (TanStack Query). | Verified in code review & Lighthouse | `BP-S16` |
| `NFR-PERF-03` | Backend & DB | Async FastAPI endpoints, indexed PostgreSQL queries, connection pooling, zero N+1 queries, pagination/filtering, Redis caching where beneficial, async Celery offloading for AI/long tasks. | Verified in load/API testing | `BP-S16` |
| `NFR-RESP-01` | Responsiveness | Fluid layouts supporting `320px` to `1920px+` without horizontal overflow or fixed-width layouts. Tested at `320px`, `375px`, `768px`, `1024px`, `1440px`, `1920px`. | 100% of MVP pages | `BP-S16`, `BP-S20 #6,10` |
| `NFR-UX-01` | Design System | Instagram-inspired light-first creator analytics UI (`#FFFFFF` canvas/cards, `#F8FAFC`/`#F1F5F9` light grey surfaces, `#E2E8F0` borders, `#0F172A`/`#475569`/`#64748B` text) with selective brand gradient (`#833AB4 → #E1306C → #F77737`, blue `#405DE6`) for primary CTAs, highlights, brand elements, and selected nav states only; original CreatorMitra branding; `Geist` headings/UI & `Inter` body with tabular numerals; semantic CSS variables ready for future Dark Mode (Light Mode only in MVP, no theme toggle); `shadcn/ui`; WCAG 2.1 AA contrast; full keyboard navigation; loading/empty/error states. | Applied across all 13 MVP pages | [`DD-001`](../03-architecture/DECISIONS.md#dd-001--instagram-inspired-light-first-design-system), [`DESIGN_SYSTEM.md`](../05-design/DESIGN_SYSTEM.md) |
| `NFR-SEC-01` | Auth & Secret Hygiene | Instagram Login OAuth `state` + `cm_oauth_state` Login-CSRF validation, rotating hashed refresh tokens (`user_sessions`), double-submit `X-CSRF-Token`, HMAC-SHA256 `signed_request` webhook verification, fail-closed startup secret checks, and zero hardcoded secrets or passwords in source/DB. | Automated & manual security review | `BP-S17`, `BP-S20 #5`, `AD-010`, `AD-011` |
| `NFR-SEC-02` | OAuth & Data Isolation | Official Meta OAuth + `state` validation, encrypted tokens at rest, token expiry/revocation, Edge/WAF/HTTPS, rate limiting, input validation, strict user-wise DB isolation, data deletion workflow. | Verified via Security Gate tests | `BP-S5B`, `BP-S17`, `BP-S20` |
| `NFR-SEC-03` | Privacy & Legal | Privacy Policy, Terms of Service, data retention policy, data deletion policy, verified dataset licenses prior to production/App Review. | Required prior to Phase 7/12 release | `BP-S17` |
| `NFR-REL-01` | Observability & Quality | Automated CI checks (lint, type-check, Pytest, Playwright, production build), Sentry error monitoring, structured logs, automated DB backups before launch. | All 5 Blueprint Quality Gates pass | `BP-S19`, `BP-S20`, `BP-S23` |

---

## 4. Open Specification Items Requiring Later Resolution

- **`UD-04` Concrete SLAs & Quotas:** Exact backend p95 API latency targets, Celery job timeout/retry limits, and per-user AI generation rate limits to be locked in `docs/04-engineering/PERFORMANCE.md` & `SECURITY.md` during Phase 2 prep. *(WCAG 2.1 AA contrast target resolved by [`DD-001`](../03-architecture/DECISIONS.md#dd-001--instagram-inspired-light-first-design-system).)*
- **`UD-05` ML Readiness Threshold:** Quantitative dataset size and label quality criteria to unlock Phase 10 custom ML training (`BP-S10`).
- **`UD-06` Auth Session Mechanism Across Split Hosting *(Resolved)*:** Resolved by `AD-005`, `AD-009`, `AD-010`, and `AD-011` (HttpOnly cookies + `user_sessions` refresh rotation + CSRF protection, cleanly separated from encrypted Meta `oauth_tokens`). Remaining deployment parameter: confirm exact cookie domain topology (`SameSite=Lax` shared parent domain vs `SameSite=None; Secure`, `UD-13`).
- **`UD-07` Secondary Design Details:** Original CreatorMitra logo/wordmark asset, darkened WCAG-compliant status badge text shades, error-red token, and elevation shadow scale to be finalized in Phase 2 UI prep.
