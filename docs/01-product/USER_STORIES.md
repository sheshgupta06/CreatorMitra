# CreatorMitra — User Stories

**Document ID:** `CM-PROD-005`  
**Phase:** Phase 0 — Documentation Foundation  
**Primary Reference:** [`PRD.md`](./PRD.md) & [`MVP_SCOPE.md`](./MVP_SCOPE.md)  
**Status:** Baseline Draft (Phase 0)

---

## 1. Story Conventions

Each story maps directly to a Persona (`PER-*`), Requirement IDs (`FR-*` / `NFR-*`), and Roadmap Phase.

---

## 2. MVP User Stories (`PER-01` Creator & `PER-02` Admin)

### Epic A: Instagram-Exclusive Authentication & Account Ownership (Phase 3-AUTH, `AD-011`)
- **`US-AUTH-01` (`PER-01`):** As a Creator with a Professional (`Creator` or `Business`) Instagram account, I want to sign up and log in using only **"Continue with Instagram"** via Meta's official Instagram Login without passwords or Google OAuth, so that my identity is securely provisioned on first login and cleanly matched on returning logins. (`FR-AUTH-01`, `FR-AUTH-02`, `FR-IG-01`)
- **`US-AUTH-02` (`PER-01`):** As a Creator, I want CreatorMitra to manage short-lived HttpOnly application sessions separately from my encrypted Instagram OAuth token and allow me to log out or disconnect Instagram cleanly, so that my workspace stays fast and my Instagram credentials remain protected. (`FR-AUTH-03`, `FR-AUTH-04`, `FR-IG-04`)
- **`US-AUTH-03` (`PER-01`):** As a Creator, I want all of my uploaded files, connected accounts, and AI outputs isolated to my account, so that no other user can view or access my data. (`FR-AUTH-06`, `NFR-SEC-02`)

### Epic B: Data Upload & Provenance Transparency (Phases 4–5)
- **`US-DATA-01` (`PER-01`):** As a Creator, I want to upload my own CSV/JSON creator or post export data, so that CreatorMitra can analyze my content even before or alongside live Meta OAuth approval. (`FR-DATA-02`, `FR-DATA-03`)
- **`US-DATA-02` (`PER-01`):** As a Creator, I want the Dashboard and Analytics pages to clearly label whether numbers come from demo data, uploaded data, or live Meta API Insights, so that I never confuse sample/public data with private reach metrics. (`FR-DATA-05`, `FR-DATA-07`, `FR-DASH-02`)

### Epic C: Dashboard, Profile Intelligence & Content Analytics (Phase 5)
- **`US-DASH-01` (`PER-01`):** As a Creator, I want a responsive, keyboard-accessible light-first analytics Dashboard (with clean white cards, tabular KPI numerals, and clear typography) displaying my available KPIs (followers, views, reach, engagement rate, top Reels, growth trends, and AI recommendations), so that I can assess my account health effortlessly on mobile or desktop. (`FR-DASH-01`, `NFR-RESP-01`, `NFR-UX-01`)
- **`US-PROF-01` (`PER-01`):** As a Creator, I want CreatorMitra to analyze my username, bio, and content to identify my niche, positioning, strengths, weaknesses, and profile optimization suggestions, so that I can sharpen my creator identity. (`FR-PROF-01`, `FR-PROF-02`)
- **`US-CONT-01` (`PER-01`):** As a Creator, I want my posts and Reels analyzed by captions, hashtags, topics, formats, posting frequency, hooks, CTAs, and available Reel duration, so that I can see what patterns correlate with better results. (`FR-CONT-01`, `FR-CONT-02`, `FR-CONT-03`)
- **`US-PERF-01` (`PER-01`):** As a Creator, I want verified performance calculations (average views, engagement rate by reach, save rate, historical comparisons) shown with their formulas and sources—and marked unavailable when source fields are missing—so that I can trust every metric. (`FR-PERF-01`, `FR-PERF-02`, `FR-PERF-03`, `FR-PERF-04`)

### Epic D: AI Growth Strategy (Phase 6)
- **`US-STRAT-01` (`PER-01`):** As a Creator, I want AI-generated content gap analysis, best-performing topic summaries, consistency insights, and weekly growth hypotheses grounded in my analytics, so that I know what to test next to grow. (`FR-STRAT-01`, `FR-STRAT-02`, `FR-STRAT-03`)

### Epic E: Instagram Token Lifecycle, Sync & Audience Insights (Phase 3-AUTH Auth/Disconnect + Phase 7 Sync — Meta Gated)
- **`US-IG-01` (`PER-01`):** As a Creator, I want my Instagram OAuth token stored encrypted server-side without ever entering my Instagram password into CreatorMitra, and to be able to disconnect or request data deletion anytime (including via Instagram settings), so that my account stays safe and Meta-compliant. (`FR-IG-01`, `FR-IG-02`, `FR-IG-04`)
- **`US-IG-02` (`PER-01`):** As a Creator, I want to see my connected Professional account status, granted permissions, token expiry, and last data sync status (and re-authorize via "Continue with Instagram" if expired), so that I know when my analytics are current. (`FR-IG-03`, `FR-IG-04`, `FR-IG-05`)
- **`US-AUD-01` (`PER-01`):** As an eligible Creator with granted Meta permissions, I want to view audience demographics (age, gender, country, city) and activity times—or a clear explanation if my account/permissions don't support them—so that I understand who watches my content. (`FR-AUD-01`, `FR-AUD-02`)

### Epic F: AI Reel Studio v1 (Phase 8)
- **`US-REEL-01` (`PER-01`):** As a Creator, I want to generate personalized Reel ideas, opening hooks, 30–45s scripts, captions, hashtags, CTAs, and voiceover instructions from text/metadata prompts grounded in my niche and analytics, so that I can produce higher-performing Reels faster. (`FR-REEL-01`, `FR-REEL-02`, `FR-REEL-03`, `FR-REEL-04`)

### Epic G: MCP Integration (Phase 9)
- **`US-MCP-01` (`PER-01`):** As a Creator, I want to connect an external MCP-compatible AI client (e.g., ChatGPT, Claude, Cursor) using my authenticated CreatorMitra credentials so it can run my authorized analytics and Reel generation tools in my isolated account context. (`FR-MCP-01`, `FR-MCP-02`, `FR-MCP-03`, `FR-MCP-04`)

### Epic H: Admin & Data Operations (Phases 3–9)
- **`US-ADM-01` (`PER-02`):** As an Admin, I want to manage users and roles (`Creator`, `Admin`), so that platform access stays controlled. (`FR-ADM-01`)
- **`US-ADM-02` (`PER-02`):** As an Admin, I want to register verified `data_sources`, track `data_import_jobs`, inspect Celery worker/API errors, and view MCP/system audit logs, so that I can ensure reliability and data compliance. (`FR-ADM-02`, `FR-ADM-03`)
- **`US-ADM-03` (`PER-02`):** As an Admin, I want to configure active AI provider settings (Gemini/OpenAI) and review AI token usage and cost telemetry, so that we can optimize cost, latency, and output quality. (`FR-ADM-04`, `FR-AI-01`, `FR-AI-02`, `FR-AI-04`)

---

## 3. Deferred User Stories (Post-MVP)

- **`US-DEF-01` (`PER-03` Brand — Phase 11):** As a Brand/Marketer, I want to search and compare creators by niche and permitted public engagement metrics, so that I can shortlist creators for partnerships. (`FR-DISC-01` — Deferred)
- **`US-DEF-02` (`PER-01` Creator — Phase 11):** As a Creator, I want to plan weekly/monthly Reel schedules (`Draft` / `Planned` / `Published`) with reminders in a Content Calendar, so that I can manage consistency. (`FR-CAL-01` — Deferred)
- **`US-DEF-03` (`PER-01` Creator — Post-v1):** As a Creator, I want to upload a Reel video for automated FFmpeg/Whisper audio transcription and hook evaluation, so that spoken hooks are analyzed automatically. (`FR-DATA-08` — Deferred)
