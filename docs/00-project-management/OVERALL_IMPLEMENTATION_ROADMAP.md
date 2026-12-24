# CreatorMitra — Overall Implementation Roadmap

**Document ID:** `CM-PM-005`  
**Status Date:** `2026-12-13`  
**Primary Sources:** [`MASTER_ROADMAP.md`](./MASTER_ROADMAP.md), [`OVERALL_PROJECT_STATUS.md`](./OVERALL_PROJECT_STATUS.md), [`PHASE_4_3_0_OAUTH_READINESS_AUDIT.md`](../04-engineering/PHASE_4_3_0_OAUTH_READINESS_AUDIT.md), [`UNIFIED_LOGIN_CONFIGURATION_STATUS.md`](../07-meta-integration/UNIFIED_LOGIN_CONFIGURATION_STATUS.md), [`MVP_SCOPE.md`](../01-product/MVP_SCOPE.md)

---

## 1. Strategic Guardrails

- **Core Product Unchanged:** CreatorMitra remains an **AI-Powered Creator Intelligence & Growth Platform** preserving all **12 original modules** and **12 original engineering phases** (`PD-003`).
- **Incremental Auth Delivery (`Phase 3-AUTH` Track):** Blueprint Phase 3 (Authentication) is currently executing through controlled engineering sub-phases (`4.1` -> `4.2` -> `4.2.1` -> `4.3.0` -> `4.3.1`–`4.3.10`).
- **Proposed Module 13 Boundary:** **Comment-to-DM Automation** is planned strictly as an additional, non-intrusive **Module 13** after core intelligence foundations or alongside dedicated Meta messaging/comment webhook milestones — never replacing `Modules 1–12`.
- **No Premature Launch Claims:** External multi-user onboarding requires verified multi-user OAuth behavior and Meta App Review (`Advanced Access`).

---

## 2. Roadmap Synchronization Matrix (Original Phases 0–12 vs. Engineering Execution)

| Master Phase | Scope & Modules Covered | Current State | Active / Next Execution Track | Dependencies & External Gates |
| :--- | :--- | :---: | :--- | :--- |
| **Phase 0** | Documentation Foundation & `DD-001` | **Done** | Locked baseline | Owner approved. |
| **Phase 1** | Research & Dataset Validation | **Done** | Locked baseline (`PD-006`–`PD-009`) | Closed. |
| **Phase 2** | Project Foundation (Specs + Code Scaffold) | **Done** | Architecture specs + `Phase 3` / `3.1` scaffolded | Complete. |
| **Phase 3** | Authentication (`Phase 3-AUTH`, `Module 2` Auth, `Module 12` RBAC) | **In Progress** | Sub-phases `4.1`, `4.2`, `4.2.1`, `4.3.0` **Done** -> Next: **Meta Unified Login Check + Stages `4.3.1`–`4.3.10`** | Redis `GETDEL`, `cryptography`, narrow `0004` deletion helper, Unified Login multi-user test, HTTPS/Tester setup. |
| **Phase 4** | Data Collection Engine (`CSV`/`JSON`/Provenance) | **Next after 4.3** | Upload endpoints, schema validators, Celery `ingestion` queue, S3 storage, `user_upload` / `synthetic_demo` isolation | `Phase 3-AUTH` user context; Celery worker container in Compose. |
| **Phase 5** | Creator Intelligence Engine (`Modules 1, 3, 4, 5`) | **Queued (after P4)** | `creator_profiles`, `media`, `analysis_reports`, Pandas/NumPy metrics, Dashboard & Analyzer UI | `Phase 4` normalized ingestion tables; clear Demo vs Real UX provenance badges. |
| **Phase 6** | AI Recommendation Engine (`Module 7`) | **Queued (after P5)** | Gemini + OpenAI configurable provider abstraction (`PD-005`), `ai_recommendations`, `ai_usage_logs` | `Phase 5` analysis reports; Gemini/OpenAI API keys. |
| **Phase 7** | Instagram Data Sync, Insights & App Review (`Module 2` Sync, `Module 6`) | **Blocked / Queued** | `meta_sync` Celery worker, ~60-day token refresh, rate limiting (`200/hr`), Audience Insights UI (`>=100` followers) | **Meta Insights permission (`not` currently in 3 Unified Login perms)**, multi-user OAuth test, **Meta App Review (`Advanced Access`)**. |
| **Phase 8** | AI Reel Studio v1 (`Module 8` — Text/Metadata) | **Queued (after P5–P6)** | Reel idea, hook, script, caption, hashtag, CTA, voiceover (`content_ideas`). *(FFmpeg/Whisper deferred per `PD-004`.)* | `Phase 6` AI abstraction & `Phase 5` niche/content reports. |
| **Phase 9** | MCP Server (`Module 11` — 12 Creator Tools) | **Queued (after P5–P8)** | Python MCP SDK, Streamable HTTP, per-user token context, `mcp_audit_logs`, Inspector verification | Phases `3, 5, 6, 7, 8` backend services. |
| **Phase 10** | ML Integration *(Post-MVP)* | **Deferred** | Feature engineering, baseline training, `model_registry`, `model_predictions` | Sufficient consented & verified historical user data (`PD-008`). |
| **Phase 11** | Advanced Features (`Modules 9, 10` + Brand Role) | **Deferred** | Brand/Marketer role, Creator Discovery, Content Calendar | Creator-First MVP completion (`PD-001`). |
| **Phase 12** | Production Launch | **Pending** | Security/load/Web Vitals testing, cloud infra hardening, PG `17`/`18` restore drill (`GAP-07`), public legal URLs & Meta Live Mode | All MVP phases + Meta App Review + Privacy/Terms/Deletion URLs. |
| **Add-On** | **Proposed Module 13 — Comment-to-DM Automation** | **Proposed (Post-MVP / Separate Track)** | Automated comment trigger rules, DM template workflows, Meta webhook event processor & audit log | **Webhook verification**, Meta **App Review (`instagram_manage_comments`, `instagram_manage_messages`)**, Unified Login multi-user verification. |

---

## 3. Recommended Next Implementation Sequence

Execute in strict, verified increments—never implementing Phase 7 Insights/Sync or Module 13 automation before Phase 4.3 authentication and Meta compatibility are verified:

```mermaid
flowchart LR
    G0["Pre-4.3.1 Gate: Verify Meta Unified Login & Multi-User OAuth"] --> S1["Stages 4.3.1-4.3.4: cryptography, Config, TokenVault, Redis State/RL, MetaClient"]
    S1 --> S2["Stages 4.3.5-4.3.7: OAuth /start+/callback, /refresh, /logout, /me, /instagram/status+disconnect"]
    S2 --> S3["Migration 0004 + Stage 4.3.8: Deauthorize & Data Deletion Webhooks"]
    S3 --> S4["Stages 4.3.9-4.3.10: Next.js Edge Proxy, Continue with Instagram UI, Dev Mode Test"]
    S4 --> P4["Phase 4: CSV/JSON Ingestion Engine + Celery Workers"]
    P4 --> P5["Phase 5: Creator Intelligence Engine (Modules 1, 3, 4, 5)"]
    P5 --> P6["Phase 6: AI Growth Strategy (Module 7 - Gemini/OpenAI)"]
    P6 --> P8["Phase 8: AI Reel Studio v1 (Module 8)"]
    S4 --> P7["Phase 7: Meta Sync + Insights Permission + App Review (Modules 2, 6)"]
    P8 --> P9["Phase 9: MCP Server (Module 11)"]
    P7 --> P9
    P9 --> P12["Phase 12: Prod Hardening & Launch"]
    P7 --> M13["Proposed Module 13: Comment-to-DM Automation (Separate Add-On)"]
    P12 --> P1011["Phases 10-11: Custom ML, Discovery, Content Calendar"]
```

### Detailed Gate Sequence

1. **Step 1 — Pre-4.3.1 Meta Unified Login Verification Gate (Blocking Decision Check):**
   - Complete Redirect URL, Login URL, and Tester account setup in Meta App Dashboard (see [`UNIFIED_LOGIN_CONFIGURATION_STATUS.md`](../07-meta-integration/UNIFIED_LOGIN_CONFIGURATION_STATUS.md)).
   - Verify whether the configured **Unified Login + System User Access Token (SUAT)** flow issues per-user OAuth tokens for third-party CreatorMitra accounts (**multi-user SaaS test**) and reconcile host/scope differences (`instagram_basic` vs `instagram_business_basic`, plus adding Insights scope for `Modules 2` & `6`).
2. **Step 2 — Backend Auth Core (`Stages 4.3.1`–`4.3.7`):**
   - Follow [`PHASE_4_3_0_OAUTH_READINESS_AUDIT.md`](../04-engineering/PHASE_4_3_0_OAUTH_READINESS_AUDIT.md) Section 8 verbatim once Step 1 clarifies exact Meta endpoints/scopes:
     - `4.3.1`: Add `cryptography`, Meta/Vault settings, startup validators, `logging.py` scrubbing.
     - `4.3.2`: Build `TokenVaultService` (`MultiFernet`) and `signed_request` HMAC verifier.
     - `4.3.3`: Build Redis single-use `GETDEL` state store (`600s` TTL), `next_path` sanitizer, and Redis rate limiter.
     - `4.3.4`: Build async `MetaInstagramClient` with `httpx.MockTransport` tests.
     - `4.3.5`–`4.3.7`: Mount `/auth/instagram/start|callback`, `/auth/refresh|logout|logout-all`, `/me`, `/instagram/status|disconnect`.
3. **Step 3 — Compliance Webhooks & Frontend Auth Shell (`Migration 0004` + `Stages 4.3.8`–`4.3.10`):**
   - Obtain owner migration approval for narrow `0004` `SECURITY DEFINER` `handle_meta_data_deletion`.
   - Implement `/instagram/deauthorize`, `/instagram/data-deletion`, and `/instagram/data-deletion/{code}` (`Stage 4.3.8`).
   - Implement Next.js `/api/v1/*` proxy rewrite, `X-CSRF-Token` + single-flight refresh in `api-client.ts`, `/login`, `/dashboard` shell, and `/data-deletion` (`Stage 4.3.9`).
   - Execute full backend (`creatormitra_test` + Redis), frontend Vitest, and Meta Development Mode Tester validation (`Stage 4.3.10`).
4. **Step 4 — Core Data & Creator Intelligence MVP (`Phases 4, 5, 6, 8` — Independent of Meta App Review):**
   - **Phase 4** enables `user_upload` (CSV/JSON Instagram exports) and clearly labeled `synthetic_demo` pipelines alongside Celery workers so CreatorMitra delivers full creator intelligence value **without waiting** on Meta App Review.
   - **Phase 5 (`Modules 1, 3, 4, 5`)**, **Phase 6 (`Module 7` AI Growth Strategy)**, and **Phase 8 (`Module 8` AI Reel Studio v1)** deliver the primary **AI-Powered Creator Intelligence & Growth Platform** experience.
5. **Step 5 — Meta Sync, Insights & MCP (`Phase 7` & `Phase 9`):**
   - Add automated `meta_sync` workers, proactive ~60-day token refresh, Audience Insights (`Module 6`, gated on Meta Insights approval & `>=100` followers), and MCP Server (`Module 11`).
6. **Step 6 — Cloud Hardening, Launch & Future Extensions (`Phase 12`, `Phases 10–11`, `Proposed Module 13`):**
   - Execute isolated PG `17`/`18` backup restore drill (`GAP-07`), legal URLs, monitoring, and launch controls (`Phase 12`).
   - Implement deferred **`Phases 10–11`** (`Custom ML`, `Module 9 Content Calendar`, `Module 10 Creator Discovery`, `Brand/Marketer` role) and/or **`Proposed Module 13` (Comment-to-DM Automation)** strictly as modular extensions once webhook verification and Meta App Review (`instagram_manage_comments`, `instagram_manage_messages`) are approved.

---

## 4. Proposed Module 13 — Comment-to-DM Automation *(Separate Future Extension)*

Added solely as an optional future module without modifying `Modules 1–12`:
- **Alignment:** Leverages the newly selected `instagram_manage_comments` and `instagram_manage_messages` permissions (contingent on multi-user SaaS verification and Meta App Review).
- **Proposed Scope (Not Started):**
  - Webhook receiver (`POST /api/v1/instagram/webhooks` + `GET` Meta hub verification challenge) with signature verification and idempotent deduplication.
  - Per-user keyword/Reel automation rules (comment trigger -> automated DM reply, cooldown limits, and opt-out/rate safeguards).
  - Isolated tables (`automation_rules`, `dm_dispatch_logs`) strictly scoped via `creatormitra_app` RLS (`owner_user_id = app.current_user_id`).
- **Required Prerequisites Before Coding Module 13:**
  1. Phase 4.3 OAuth & multi-user SaaS compatibility verified.
  2. Webhook callback URL verified in Meta App Dashboard.
  3. Meta App Review approval (`Advanced Access`) for `instagram_manage_comments` and `instagram_manage_messages` + Meta 24-hour messaging window / anti-spam policy compliance review.
