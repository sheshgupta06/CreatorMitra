# CreatorMitra — User Flows

**Document ID:** `CM-DES-001`  
**Phase:** Phase 0 — Documentation Foundation  
**Primary Reference:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Sections 5, 8, 9, 11, 15) & [`MVP_SCOPE.md`](../01-product/MVP_SCOPE.md)  
**Status:** Baseline Draft (Phase 0)

---

## 1. Navigation & Page Map (MVP — 13 Pages)

Per `BP-S15` and `Approved Decision #1`:
- **Public:** Landing Page → Login (`Continue with Instagram` only) + Data Deletion Status Page *(email/password signup, email verification, password reset, and Google OAuth removed per `AD-011`)*
- **Creator Workspace:** Creator Dashboard, Instagram Connect, Profile Intelligence, Content Analytics, Audience Insights, AI Growth Strategy, AI Reel Studio, MCP Integrations, Settings
- **Admin Workspace:** Admin Dashboard
- **Deferred to Phase 11:** Creator Discovery, Content Calendar

---

## 2. Core MVP User Flows

### `UF-01`: Creator Onboarding & Returning Login ("Continue with Instagram") (`FR-AUTH-01`–`04`, `AD-011`)
```text
Landing Page / Login Page
  → Click "Continue with Instagram" (sole user-facing auth entrypoint)
  → FastAPI Generates Single-Use Redis `state` + `cm_oauth_state` HttpOnly Cookie
  → Redirect to Meta Instagram Login Screen (requests `instagram_business_basic` & `instagram_business_manage_insights`)
  → Creator Approves Permissions → Meta Redirects with `code` + `state` to `/api/v1/auth/instagram/callback`
  → Backend Validates `state`, Exchanges Code for Short-Lived & Long-Lived Token, Calls `graph.instagram.com/me`
  → Verify Professional Account Eligibility (`Creator` or `Business`)
  → [First-Time Login] Create `users` + `user_roles('creator')` + `social_accounts` + Encrypted `oauth_tokens`
  → [Returning Login] Match `(platform='instagram', ig_user_id)` -> Update `social_accounts` & Refresh `oauth_tokens`
  → Create FastAPI Application Session (`user_sessions`) & Set HttpOnly Session Cookies (`cm_access_token`, `cm_refresh_token`, `cm_csrf_token`)
  → Redirect to Creator Dashboard (`/dashboard`)
```
- **Error / Eligibility / Rollout Branches:**
  - *Personal Account:* Rejected cleanly without creating a user or saving tokens; UI guides creator on switching to a free Instagram **Creator** or **Business** account.
  - *Cancelled / State Mismatch:* User cancels (`access_denied`) or `state`/cookie validation fails → redirect to `/login?error=...` with safe retry CTA.
  - *Development Mode vs Public Onboarding:* Prior to **Meta App Review (Advanced Access)**, only Instagram Professional accounts added as **App Admin / Developer / Tester** in the Meta App Dashboard can authorize via Instagram Login.
  - *Partial Permissions:* If user grants `instagram_business_basic` but declines `instagram_business_manage_insights`, login succeeds with `connection_status='connected'`, while Insights/Module 6 metrics display a clear permission prompt rather than fabricated numbers.

---

### `UF-02`: Data Ingestion Without Live Meta Sync (`FR-DATA-02`, `FR-DATA-03`, `FR-DASH-02`)
```text
Authenticated Creator (Dashboard / Settings) → Upload CSV or JSON Export
  → Backend Validates Schema & Assigns Provenance (`user_upload`, `collected_at`, `source_id`)
  → Celery Job Cleans & Stores Media + Available Metrics
  → Trigger Creator Intelligence Engine (Profile, Content, Performance Reports)
  → Dashboard Displays Metrics with Explicit "User Uploaded Data" Provenance Badge
     (Missing fields e.g. Reach/Saves shown as "Unavailable", never fabricated)
```

---

### `UF-03`: Instagram Token Lifecycle, Sync, Disconnect & Deletion (`BP-S5B`, `FR-IG-02`–`05`, `AD-011`)
```text
Authenticated Creator (Separate App Session via HttpOnly Cookies)
  ├── [Phase 7 — Meta Sync] Click "Sync Now" or Scheduled Job → Celery Worker Uses Decrypted `oauth_tokens`
  │     → Fetch Authorized Profile, Media & Permitted Insights (`meta_api`) → Update Dashboard ("Live Meta API" Badge)
  ├── [Token Expiry / Error 190] `social_accounts.connection_status` Transitions to `expired` / `revoked`
  │     → Creator Remains in App Session (if valid) Seeing "Reconnect Instagram" Banner → Clicks to Re-Authorize
  ├── [Disconnect Instagram] Click "Disconnect Instagram" → Revoke/Clear `oauth_tokens`, Halt Sync, Mark `disconnected`
  │     → Revoke Active `user_sessions` & Clear App Cookies (User Returns to Login; Re-Auth Logs Back Into Same Account)
  └── [Meta Deauthorize / Data Deletion] Meta Sends HMAC-Signed `signed_request` Webhook
        → Deauthorize Revokes `oauth_tokens` + `user_sessions`; Data Deletion Purges User Data & Returns Confirmation URL/Code
```
- **Permission Gate:** Audience Insights (`Module 6`) and private media Insights (`views`, `reach`, `saves`, `shares`) remain gated on `instagram_business_manage_insights` permission and Meta eligibility (`>= 100` followers for demographic/online_followers endpoints); unpermitted or ineligible metrics render explicit status notices (`permission_missing` / `insufficient_followers`), never `0`.

---

### `UF-04`: Analytics Inspection & AI Growth Strategy (`FR-PROF-*`, `FR-CONT-*`, `FR-PERF-*`, `FR-STRAT-*`)
```text
Creator → Profile Intelligence / Content Analytics / Audience Insights
  → Inspect Niche, Bio Suggestions, Format/Hook/CTA Patterns & Verified Metrics
  → Navigate to AI Growth Strategy → Click "Generate / Refresh Growth Strategy"
  → FastAPI Enqueues Celery Job → Configurable AI Provider (Gemini or OpenAI)
  → Validate Structured JSON Output → Persist to `ai_recommendations` + Log Usage/Cost
  → UI Displays Hypotheses, Content Gaps & Weekly Recommendations
```
- **Error / Edge Branches:** Missing required performance data shows guided empty state; AI provider timeout triggers configured fallback/retry and user-friendly retry state.

---

### `UF-05`: AI Reel Studio v1 — Text & Metadata Generation (`FR-REEL-01`–`04`)
```text
Creator → AI Reel Studio → Enter Topic / Goal / Optional Constraints (Text/Metadata)
  → Backend Loads Creator Niche, Profile Intelligence & Top-Performing Context
  → Async AI Generation via Provider Abstraction (Gemini / OpenAI)
  → Validate Structured Output (Idea, Hook, 30–45s Script, Caption, Hashtags, CTA, Voiceover)
  → Save to `content_ideas` + Log Usage/Cost → Display Editable Result in Workspace
```

---

### `UF-06`: External AI Client via MCP Server (`BP-S11`, `FR-MCP-01`–`04`)
```text
Creator → MCP Integrations Page → Authorize / Obtain Personal MCP Credentials
  → External Client (ChatGPT / Claude / Cursor) Connects via Streamable HTTP
  → User Asks: "Analyze my Instagram account and suggest why my recent Reels are underperforming"
  → MCP Server Authenticates User → Enforces Per-User Isolation & Tool Authorization
  → Calls FastAPI Services (`get_instagram_media`, `get_reel_insights`, `analyze_content_strategy`, etc.)
  → Writes `mcp_audit_logs` → Returns Structured Response to AI Client
```

---

### `UF-07`: Admin Monitoring & Data Source Governance (`FR-ADM-01`–`04`)
```text
Admin Login → Admin Dashboard
  ├── Manage Users & Roles (`Creator` / `Admin`)
  ├── Register Verified `data_sources` (license, source type) & Monitor `data_import_jobs`
  ├── Inspect Celery Queues, Meta/AI API Error Logs & AI Cost/Usage Telemetry
  └── Update Configurable AI Provider Routing Settings
```

---

## 3. Deferred Flows (Phase 11)

- **`UF-DEF-01`:** Brand/Marketer Creator Discovery & Comparison (`FR-DISC-01`).
- **`UF-DEF-02`:** Creator Content Calendar Planning & Reminders (`FR-CAL-01`).
