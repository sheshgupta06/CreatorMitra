# CreatorMitra — User Personas

**Document ID:** `CM-PROD-004`  
**Phase:** Phase 0 — Documentation Foundation  
**Primary Reference:** [`CreatorMitra_Blueprint.pdf`](./CreatorMitra_Blueprint.pdf) (Sections 1, 3, 4, 11)  
**Status:** Baseline Draft (Phase 0)

---

## 1. Persona Summary & MVP Status

| Persona ID | Role Name | Blueprint Ref | MVP Status | Primary Modules |
| :--- | :--- | :--- | :--- | :--- |
| `PER-01` | **Instagram Creator** | `BP-S3A` | **Primary MVP Persona** (Phases 3–9) | Modules 1–8, 11 |
| `PER-02` | **Platform Admin** | `BP-S3C` | **Operational MVP Persona** (Phases 3–9) | Module 12 |
| `PER-03` | **Brand / Marketer** | `BP-S3B` | **Deferred to Phase 11** (`Approved Decision #1`) | Module 10 (Future) |

---

## 2. Detailed Persona Profiles

### `PER-01` — Instagram Creator *(Primary MVP User)*
- **Profile (`BP-S1.1`, `BP-S3A`):** Independent Instagram creator or educator (e.g., AI & Technology, coding, education, lifestyle) publishing posts and Reels who wants data-driven clarity rather than generic AI guesses.
- **Goals:**
  - Understand account performance, niche positioning, and top-performing content formats.
  - Identify content gaps and concrete hypotheses to improve reach, saves, and engagement.
  - Generate personalized Reel ideas, hooks, 30–45s scripts, captions, hashtags, CTAs, and voiceover instructions aligned with their actual profile.
  - Query their own authorized CreatorMitra insights directly inside external AI assistants (ChatGPT, Claude, Cursor) via MCP.
- **Constraints & Pain Points:**
  - Reluctance to share Instagram passwords with third-party apps (requires official Meta OAuth only).
  - Distrust of tools that fabricate reach/insights or mix demo metrics with real metrics.
  - Varying Instagram account types/permissions meaning some Insights or demographic fields may not always be available.
- **MVP Scope Note:** Uses Dashboard, Instagram Connect, Profile Intelligence, Content Analyzer, Performance Analytics, Audience Insights (where Meta-permitted), AI Growth Strategy, AI Reel Studio v1 (text/metadata), and MCP Integrations. Content Calendar is deferred to Phase 11.

---

### `PER-02` — Platform Admin *(Operational MVP User)*
- **Profile (`BP-S3C`, `BP-S4 Mod 12`):** Technical or operations administrator responsible for CreatorMitra reliability, dataset governance, AI provider configuration, and auditability.
- **Goals:**
  - Manage user accounts and role permissions (`Creator`, `Admin`).
  - Register and audit external datasets (`data_sources`) and monitor ingestion jobs (`data_import_jobs`).
  - Monitor Celery background queues, external API errors (Meta, Gemini, OpenAI), AI usage/cost telemetry, and MCP/system audit logs.
  - Enforce strict compliance with dataset licenses and data provenance rules.
- **Constraints & Pain Points:**
  - Must ensure no unverified dataset enters production pipelines.
  - Needs clear visibility into AI token costs and Meta API failures without exposing user OAuth tokens or private credentials.

---

### `PER-03` — Brand / Marketer *(Deferred to Phase 11)*
- **Profile (`BP-S3B`, `BP-S4 Mod 10`):** Brand manager or influencer marketer looking to discover relevant creators, inspect permitted public profile/engagement signals, and compare creators across niches.
- **Goals (Phase 11+):**
  - Search creators by niche and category.
  - Compare public follower counts and permitted public engagement metrics.
  - Manage creator campaigns in future iterations.
- **MVP Exclusion Note:** Explicitly deferred to **Phase 11** per `Approved Decision #1` so Phases 1–9 focus exclusively on the Creator-First MVP. Must not be implemented in MVP auth, UI, or discovery workflows.
