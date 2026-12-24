# CreatorMitra — Risk Register

**Document ID:** `CM-PM-003`  
**Phase:** Phase 0 — Documentation Foundation  
**Primary Reference:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf)  
**Status:** Baseline Draft (Phase 0)

---

## 1. Risk Scoring Scale

- **Likelihood / Impact:** `Low` | `Medium` | `High`
- **Overall Severity:** `Medium` | `High` | `Critical`

---

## 2. Active Project Risks

| Risk ID | Category | Risk Description | Source / Driver | Likelihood | Impact | Severity | Mitigation Strategy | Owner / Trigger Phase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **RSK-01** | Meta API & Compliance | Meta Graph / Instagram API permissions or Insights fields (e.g., reach, saves, audience demographics) may be restricted by account type, policy changes, or App Review rejection/delays. | `BP-S4 Mod 6`, `BP-S5B`, `BP-S6B` | High | High | **Critical** | Verify official Meta documentation in `docs/07-meta-integration/` before Phase 7 coding; design Analytics & UI to degrade gracefully when fields are unavailable; validate early with own Test Instagram Account; never promise unsupported capabilities. | Product Owner + Backend Lead (Phase 0 / Phase 7) |
| **RSK-02** | Data Provenance & Integrity | Mixing public research metrics (`public_dataset` / `paid_provider`) with private account Insights (`meta_api`), or presenting `synthetic_demo` data as live metrics, violates core product trust and compliance. | `BP-S4 Mod 1`, `BP-S6`, `BP-S14`, `BP-S20 #4` | Medium | High | **High** | Enforce mandatory `source_type` provenance fields at DB schema level; separate pipeline queries; display explicit UI source/demo badges; add automated tests verifying provenance isolation. | Backend + Frontend Leads (Phases 2, 4, 5) |
| **RSK-03** | Dataset Availability & Licensing | Shortlisted research datasets (`2,180`, `7,730`, `6,850`, `33,935`, Kaggle) may have inaccurate counts, stale/missing fields, PII, or non-commercial licenses blocking SaaS use. | `BP-S7`, `BP-S17`, `BP-S24 #7` | High | Medium | **High** | Treat all shortlisted counts as unverified; execute 13-point Dataset Validation & License Audit in Phase 1 before ingestion; block any unverified or non-compliant source. | Research / Data Lead (Phase 1) |
| **RSK-04** | Security — OAuth & Token Leakage | Improper storage, missing `state` validation, or weak user isolation could expose Instagram OAuth tokens (`oauth_tokens`) or allow cross-user data access. | `BP-S5B`, `BP-S14`, `BP-S17` | Low | Critical | **High** | Encrypt tokens at rest; enforce CSRF `state` check on OAuth callback; implement user-ownership scoping in repositories; run dedicated security test suite & audit before Phase 7/12 exit. | Backend / Security Lead (Phases 3, 7, 12) |
| **RSK-05** | MCP Security & Client Compatibility | External AI clients (ChatGPT, Claude, Cursor) may have differing Streamable HTTP / auth expectations, or misconfigured MCP tools could leak cross-user context. | `BP-S11`, `BP-S17` | Medium | High | **High** | Enforce per-user authentication and tool-level authorization in FastAPI; prohibit any shared global Instagram token; log all calls in `mcp_audit_logs`; test rigorously with MCP Inspector in Phase 9. | Backend Lead (Phase 9) |
| **RSK-06** | AI Cost, Latency & Output Quality | Unbounded Gemini/OpenAI API calls, inconsistent JSON outputs, or provider outages could inflate costs or break structured storage (`ai_recommendations`, `content_ideas`). | `BP-S9`, `Approved Decision #5` | Medium | High | **High** | Use provider abstraction with configurable primary/fallback routing; enforce Pydantic schema validation + retries; execute via async Celery jobs; track token usage and cost per request/user (`FR-AI-04`); evaluate providers empirically before launch. | AI / Backend Lead (Phases 6, 8) |
| **RSK-07** | Video Processing Scope Creep | Prematurely enabling FFmpeg + Whisper video transcription without file size, storage, or worker capacity limits could block APIs and spike AWS S3/compute costs. | `BP-S12`, `BP-S16`, `Approved Decision #4` | Medium | Medium | **Medium** | Deferred out of AI Reel Studio MVP v1 (`Approved Decision #4`); require separate architectural & cost validation before unlocking `video_analysis` pipeline. | Product Owner + Architecture Lead (Post-v1) |
| **RSK-08** | Custom ML Premature Training | Training predictive models (`XGBoost`, `LightGBM`, `BERT`) on small, unrepresentative, or leaky datasets would produce misleading predictions. | `BP-S10`, `BP-S24 #9` | Medium | Medium | **Medium** | Keep Phase 10 strictly post-MVP; enforce time-based evaluation splits and minimum verified dataset readiness criteria (`UD-05`) before enabling predictions. | ML Lead (Phase 10) |
| **RSK-09** | Cross-Origin & Split-Hosting Latency | Hosting Next.js on Vercel and FastAPI/PostgreSQL/Redis on AWS may introduce CORS/cookie auth issues or API latency impacting Core Web Vitals. | `BP-S16`, `BP-S23` | Medium | Medium | **Medium** | Specify auth session architecture (cookies vs. bearer tokens) and region co-location in Phase 2 `ARCHITECTURE.md`; measure CWV (`LCP <= 2.5s`, `INP <= 200ms`, `CLS <= 0.1`) continuously. | Architecture Lead (Phases 2, 12) |
| **RSK-10** | Legal & App Review Readiness | Missing Privacy Policy, Terms of Service, Data Retention Policy, or Meta-compliant Data Deletion callback blocks Meta App Review and production launch. | `BP-S17`, `BP-S5B` | High | High | **High** | Draft legal/data-deletion requirements prior to Phase 7 Meta App Review submission; implement user disconnect + data deletion workflow in database design. | Product Owner (Phases 2, 7, 12) |
| **RSK-11** | Scope Creep & AI Agent Drift | Allowing implementation before architecture/docs or adding Phase 11 features (Brand/Discovery/Calendar) into MVP delays core value delivery. | `BP-S20`, `Approved Decision #1` | Medium | High | **High** | Enforce Phase 0–12 gate discipline, `MVP_SCOPE.md` boundaries, and Blueprint Section 20's 15 mandatory AI agent rules. | Product Owner + Engineering Lead (All Phases) |

---

## 3. Risk Review Cadence

- Review and update this Risk Register at **every phase boundary** (Phase 0 → Phase 1 → Phase 2, etc.) and immediately upon any Meta API verification finding or dataset audit failure.
