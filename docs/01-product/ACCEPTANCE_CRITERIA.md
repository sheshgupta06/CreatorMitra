# CreatorMitra — Acceptance Criteria

**Document ID:** `CM-PROD-006`  
**Phase:** Phase 0 — Documentation Foundation  
**Primary Reference:** [`PRD.md`](./PRD.md) & [`CreatorMitra_Blueprint.pdf`](./CreatorMitra_Blueprint.pdf) (Sections 16, 17, 19, 20)  
**Status:** Baseline Draft (Phase 0)

---

## 1. Global Blueprint Quality Gates (`BP-S20`)

No MVP module or phase may be marked complete unless all 5 Blueprint Quality Gates pass:

| Gate | Mandatory Verification Criteria |
| :--- | :--- |
| **Responsive Gate** | Every implemented page renders cleanly without horizontal overflow across `320px`, `375px`, `768px`, `1024px`, `1440px`, and `1920px`. |
| **Performance Gate** | Production build meets `LCP <= 2.5s`, `INP <= 200ms`, `CLS <= 0.1`; no N+1 DB queries; heavy charts lazy-loaded; AI/sync jobs non-blocking. |
| **Code Quality Gate** | Reusable components, Modular Monolith separation, TypeScript/Python type checks and linters pass with zero errors. |
| **Functional Gate** | All UI controls connect to real backend APIs/DB workflows (no stubbed fake success), with explicit loading, empty, and error states. |
| **Security Gate** | Auth, RBAC, user data isolation, OAuth state validation, encrypted token storage, rate limiting, and zero hardcoded secrets verified. |

---

## 2. Module-Level Acceptance Criteria

### `AC-AUTH` — Platform Authentication & Isolation (`FR-AUTH-01`–`06`, `AD-011`)
- **`AC-AUTH-01`:** Landing/Login UI exposes **"Continue with Instagram"** as the **only** signup and login mechanism (zero email/password forms, password-reset links, or Google OAuth controls). First-time authorization with an eligible Professional (`Creator`/`Business`) account atomically creates `users`, `user_roles('creator')`, `social_accounts`, encrypted `oauth_tokens`, and `user_sessions`; Personal Instagram accounts are rejected without creating user or token records.
- **`AC-AUTH-02`:** Returning-user authorization via **"Continue with Instagram"** resolves the existing `users` row deterministically via `(platform='instagram', ig_user_id)` without creating duplicate accounts, updates `oauth_tokens`, issues separate CreatorMitra HttpOnly session cookies (`cm_access_token`, `cm_refresh_token`) backed by `user_sessions`, and enforces refresh-token rotation + family revocation on token reuse.
- **`AC-AUTH-03`:** Calling `POST /api/v1/auth/logout`, `POST /api/v1/auth/logout-all`, `POST /api/v1/instagram/disconnect`, `DELETE /api/v1/me`, or receiving a valid Meta `deauthorize` webhook revokes active `user_sessions` (and on disconnect/deauthorize/deletion revokes/purges `oauth_tokens`), causing subsequent protected API requests with prior session cookies to fail with `401`. *(Replaces deprecated password-reset verification.)*
- **`AC-AUTH-04`:** API requests from `Creator A` targeting `Creator B`'s `social_accounts`, `media`, `analysis_reports`, `ai_recommendations`, or `content_ideas` return `403`/`404` (verified by automated isolation tests).
- **`AC-AUTH-05`:** Non-admin users receive `403 Forbidden` on all Admin endpoints.

### `AC-DATA` — Ingestion & Provenance (`FR-DATA-01`–`07`)
- **`AC-DATA-01`:** Valid CSV/JSON uploads create a `data_import_jobs` record, transition through Celery processing to `completed`, and persist normalized rows with `source_type = user_upload`, `collected_at`, and `source_id`.
- **`AC-DATA-02`:** Malformed CSV/JSON uploads fail gracefully with row/field validation messages and never corrupt existing records.
- **`AC-DATA-03`:** Database records from `public_dataset` / `paid_provider` cannot be queried or returned as `meta_api` private Insights.
- **`AC-DATA-04`:** Any `synthetic_demo` dataset rendered in UI carries a prominent non-dismissible demo indicator.

### `AC-DASH` / `AC-PROF` / `AC-CONT` / `AC-PERF` — Creator Intelligence (`FR-DASH-*`, `FR-PROF-*`, `FR-CONT-*`, `FR-PERF-*`)
- **`AC-PERF-01`:** When `reach > 0` and interactions exist, `Engagement Rate by Reach` equals `(Likes + Comments + Shares + Saves) / Reach * 100` and `Save Rate` equals `Saves / Reach * 100`; when `reach` is `0` or missing, both return `Unavailable` (`null`) rather than `0` or fabricated estimates.
- **`AC-PERF-02`:** Every displayed KPI includes tooltip/metadata showing its formula and `source_type`.
- **`AC-PROF-01`:** Profile Intelligence produces non-empty niche, category, positioning, strengths, weaknesses, and optimization suggestions from stored profile/media context.
- **`AC-CONT-01`:** Content Analyzer extracts captions, hashtags, topic labels, posting frequency, hooks, and CTAs; Reel duration analysis displays only when duration metadata exists.

### `AC-STRAT` & `AC-AI` — AI Growth Strategy & Provider Abstraction (`FR-STRAT-*`, `FR-AI-01`–`04`)
- **`AC-AI-01`:** Switching configured provider between `Gemini` and `OpenAI` requires configuration change only—zero code edits in `AI Growth Strategy` or `AI Reel Studio` business modules.
- **`AC-AI-02`:** Every AI generation job records provider, model, token counts, estimated cost, latency, and completion/error status.
- **`AC-AI-03`:** Malformed LLM responses fail Pydantic validation, trigger configured retry/fallback, and never persist invalid JSON to `ai_recommendations` or `content_ideas`.
- **`AC-STRAT-01`:** Generated growth strategies explicitly reference the creator's analyzed metrics/gaps and include non-guarantee hypothesis framing.

### `AC-IG` & `AC-AUD` — Instagram Connect, Lifecycles & Audience Insights (`FR-IG-01`–`05`, `FR-AUD-01`–`02`)
- **`AC-IG-01`:** Initiating **"Continue with Instagram"** stores single-use Redis `state` bound to `cm_oauth_state` cookie and redirects to Meta Instagram Login; callbacks with missing, expired, replayed, or mismatched `state`/cookie are rejected safely (`Login-CSRF` protection). Automated tests cover both Development Mode Tester simulation and mocked Meta errors (`access_denied`, Personal account rejection).
- **`AC-IG-02`:** Stored `oauth_tokens` values are encrypted in PostgreSQL (`Fernet`/`MultiFernet` — ciphertext never equals plaintext and never appears in JWTs, cookies, API responses, or logs).
- **`AC-IG-03`:** Disconnecting an Instagram account or receiving a signed Meta `deauthorize` callback updates `social_accounts.connection_status`, revokes/clears `oauth_tokens`, halts background sync jobs, and invalidates active `user_sessions`; a signed Meta `data-deletion` request verifies HMAC-SHA256 and returns `{ url, confirmation_code }`.
- **`AC-AUD-01`:** Permitted Insights (`views`, `reach`, `saves`, `shares`, `audience_insights`) are synced and displayed **only** when `instagram_business_manage_insights` is granted and Meta eligibility (`Professional` account + `>= 100` followers for demographics/online_followers) holds; otherwise UI displays accurate availability status (`permission_missing` / `insufficient_followers`) without errors or fabricated zeros.

### `AC-REEL` — AI Reel Studio v1 (`FR-REEL-01`–`04`)
- **`AC-REEL-01`:** Submitting a text/metadata Reel request generates and persists a structured output containing Idea, Hook, Script, Caption, Hashtags, CTA, Voiceover Instructions, and Format Suggestion tailored to the creator's niche/analysis.
- **`AC-REEL-02`:** No FFmpeg/Whisper binary execution or video upload endpoint is exposed in MVP v1 (`Approved Decision #4`).

### `AC-MCP` — MCP Server (`FR-MCP-01`–`04`)
- **`AC-MCP-01`:** All 12 MVP MCP tools pass schema, input validation, and execution verification in **MCP Inspector** over **Streamable HTTP**.
- **`AC-MCP-02`:** Unauthenticated MCP requests are rejected; authenticated requests for `User A` can never read or mutate `User B`'s data.
- **`AC-MCP-03`:** Every MCP tool invocation creates a corresponding `mcp_audit_logs` entry containing user ID, tool name, timestamp, status, and sanitized outcome.

### `AC-ADM` — Admin & Data Management (`FR-ADM-01`–`04`)
- **`AC-ADM-01`:** Admin can inspect all `data_sources`, `data_import_jobs`, Celery job failures, API error logs, and AI usage/cost aggregates in the Admin Dashboard.

### `AC-UX` — Design System, Contrast & Accessibility (`NFR-UX-01`, `NFR-RESP-01`, [`DD-001`](../03-architecture/DECISIONS.md#dd-001--instagram-inspired-light-first-design-system))
- **`AC-UX-01`:** MVP renders in Light Mode only using semantic CSS variables (`#FFFFFF` canvas/cards, `#F8FAFC`/`#F1F5F9` secondary/muted surfaces, `#E2E8F0` borders, `#0F172A`/`#475569`/`#64748B` text) with no theme toggle exposed in the UI.
- **`AC-UX-02`:** Brand gradients (`#833AB4 → #E1306C → #F77737`) appear exclusively on primary CTAs, important highlights, brand identity elements, and selected navigation states—never on full-page backgrounds, card bodies, or dense analytics tables; original CreatorMitra branding is used without copying Instagram's logo or UI chrome.
- **`AC-UX-03`:** Headings/UI render in `Geist`, body/analytics render in `Inter`, and all KPI numerals use `tabular-nums`.
- **`AC-UX-04`:** All text, badges, buttons, and interactive controls meet **WCAG 2.1 AA** contrast (`>= 4.5:1` normal text, `>= 3:1` large text/UI), support complete keyboard navigation (`Tab`, `Shift+Tab`, `Enter`/`Space`, `Escape`, skip link, visible `:focus-visible` ring), and pass responsive checks across `320px`, `375px`, `768px`, `1024px`, `1440px`, and `1920px`.

---

## 3. Items Pending Quantitative Thresholds (`UD-04`, `UD-07`)

Before Phase 2 / Phase 12 test execution, human engineering sign-off is required for:
- Backend p95 API response time (ms) and Celery job timeout limits (`UD-04`).
- Rate limits per IP/user on Auth, AI Generation, and MCP endpoints (`UD-04`).
- Exact error-red token, darkened WCAG-compliant status badge text tokens, elevation shadow scale, and final CreatorMitra logo asset (`UD-07`). *(WCAG 2.1 AA contrast target is confirmed by `DD-001`.)*
