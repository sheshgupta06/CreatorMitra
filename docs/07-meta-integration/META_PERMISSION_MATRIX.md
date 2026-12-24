# CreatorMitra — Meta Permission Matrix (`Modules 1–12` + `Proposed Module 13`)

**Document ID:** `CM-META-007`  
**Phase:** Phase 4.3.0.2 — Unified Login Architecture Reconciliation *(Read-Only Specification)*  
**Primary References:** [`PRD.md`](../01-product/PRD.md), [`MVP_SCOPE.md`](../01-product/MVP_SCOPE.md), [`META_INTEGRATION_ARCHITECTURE.md`](./META_INTEGRATION_ARCHITECTURE.md), [`UNIFIED_LOGIN_CONFIGURATION_STATUS.md`](./UNIFIED_LOGIN_CONFIGURATION_STATUS.md), [`META_UNIFIED_LOGIN_COMPATIBILITY_REPORT.md`](./META_UNIFIED_LOGIN_COMPATIBILITY_REPORT.md), [`UNIFIED_LOGIN_ARCHITECTURE.md`](./UNIFIED_LOGIN_ARCHITECTURE.md)  
**Policy Rule:** Never assume unavailable Instagram metrics or unapproved Meta permissions can be reconstructed. Always degrade gracefully (`PD-007`, `AD-008`).

---

## 1. Current Meta App Permission Selection vs. Required Architecture Scopes

| Meta Permission (`Unified Login / Graph API`) | Equivalent under Standalone *Instagram Login* | Current Dashboard Status (`2026-12-13`) | Approval Tier Needed for External SaaS | Primary CreatorMitra Consumer |
| :--- | :--- | :---: | :--- | :--- |
| **`instagram_basic`** | `instagram_business_basic` | **Selected** *(Not Reviewed)* | Meta App Review (`Advanced Access`) | `Module 2` Connect, `Module 3` Profile, `Module 4` Captions/Media, `Module 5` Basic Counts (likes/comments) |
| **`instagram_manage_insights`** | `instagram_business_manage_insights` | **Configured *(Not Approved / Unverified via API)*** | Meta App Review (`Advanced Access`) + Business Verification | **`Module 2` Insights Sync**, **`Module 5` Reach/Views/Saves/Shares**, **`Module 6` Audience Insights** |
| **`instagram_manage_messages`** | `instagram_business_manage_messages` | **Selected** *(Not Reviewed)* | Meta App Review (`Advanced Access`) | **Proposed `Module 13` — Comment-to-DM Automation** *(Not used by Modules 1–12)* |
| **`instagram_manage_comments`** | `instagram_business_manage_comments` | **Selected** *(Not Reviewed)* | Meta App Review (`Advanced Access`) | **Proposed `Module 13` — Comment-to-DM Automation** *(Future comment moderation/reply in Blueprint Out-of-Scope)* |
| *(`instagram_content_publish`)* | *(`instagram_business_content_publish`)* | *Not Selected / Not Requested* | — | Blueprint Out-of-Scope / Future Phase 11+ auto-publishing |

---

## 2. Module-by-Module Permission & Data Provenance Matrix (`Original Modules 1–12`)

CreatorMitra's 3-source data strategy (`PD-007`: `user_upload`, `meta_api`, `synthetic_demo`) ensures **Phases 4, 5, 6, and 8** can operate cleanly via user-uploaded exports (`user_upload`) even before Meta Insights App Review completes, while clearly marking missing `meta_api` metrics as `null` (`availability_status = 'permission_missing'`).

| # | Original Product Module | MVP Phase | Required Meta Permissions (`meta_api` Mode) | Fallback Without Meta / Missing Insights | Current Readiness Status |
| :-: | :--- | :---: | :--- | :--- | :--- |
| **1** | **Dashboard** | Phase 5 | `instagram_basic` + `instagram_manage_insights` *(for live Meta KPIs)* | Full KPI dashboard works on `user_upload` / labeled `synthetic_demo`. | Scope preserved; awaits Phase 4–5 code. |
| **2** | **Instagram Connect & Lifecycle** | Phase 3 & Phase 7 | `instagram_basic` *(Auth/Profile/Media)*; **`instagram_manage_insights`** *(Media Insights Sync in Phase 7)* | Auth login succeeds with `instagram_basic`; Insights sync marks `permission_missing` cleanly if Insights declined/unverified. | `instagram_manage_insights` **Configured**; **NOT yet App Review approved or verified via actual API request** (`Phase 7` gated). |
| **3** | **Profile Intelligence** | Phase 5 | `instagram_basic` *(bio, username, followers/media counts where exposed)* | Works via `user_upload` / `synthetic_demo`. | Preserved unchanged. |
| **4** | **Content Analyzer** | Phase 5 | `instagram_basic` *(captions, hashtags, timestamps, media type)* | Works via `user_upload` / `synthetic_demo`. | Preserved unchanged. |
| **5** | **Performance Analytics** | Phase 5 | `instagram_basic` *(likes, comments)* + **`instagram_manage_insights`** *(`views`, `reach`, `saves`, `shares`)* | Computes only metrics present in upload; never estimates missing Reach-based Engagement Rate. | `instagram_manage_insights` **Configured**; live Meta ER **Unverified / Unapproved**. |
| **6** | **Audience Insights** | Phase 7 | **`instagram_manage_insights`** + **Business/Creator `>= 100` followers** | Displays explicit `permission_missing` or `insufficient_followers` state; never shows fake zeros (`AD-008`). | `instagram_manage_insights` **Configured**; **Blocked** until App Review, live API verification & `>= 100` follower rule. |
| **7** | **AI Growth Strategy** | Phase 6 | None directly *(consumes `Modules 3–5` reports via Gemini/OpenAI abstraction `PD-005`)* | Fully unblocked via `Phase 4` `user_upload` analytics. | Preserved unchanged. |
| **8** | **AI Reel Studio (v1)** | Phase 8 | None directly *(text & metadata generation via Gemini/OpenAI; FFmpeg/Whisper deferred `PD-004`)* | Fully unblocked via `Phase 4–6`. | Preserved unchanged. |
| **9** | **Content Calendar** | Phase 11 *(Deferred)* | None for planning (`Draft`/`Planned`); optional future `instagram_content_publish` if auto-publishing later added | Deferred per `PD-001`. | Deferred unchanged. |
| **10** | **Creator Discovery** | Phase 11 *(Deferred)* | Subject to Meta Platform Terms & verified discovery endpoints at Phase 11 | Deferred with `Brand / Marketer` role per `PD-001`. | Deferred unchanged. |
| **11** | **MCP Integration** | Phase 9 | Inherits caller's `user_id` permissions (`Modules 1–8` read/strategy tools; no `publish`/`reply` in MVP) | Per-user `owner_user_id` isolation & `mcp_audit_logs`. | Preserved unchanged. |
| **12** | **Admin & Data Management** | Phases 3–9 | None (`require_role("admin")`, single Super Admin `AD-015`) | Platform operational routes. | DB guard active (`4.2.1`). |

---

## 3. Instagram Insights Permission & Metric Governance (`Modules 2, 5, 6`)

Per verified Meta Platform documentation (`developers.facebook.com`) and [`META_INTEGRATION_ARCHITECTURE.md`](./META_INTEGRATION_ARCHITECTURE.md):

1. **Required Scope:** **`instagram_manage_insights`** (for `graph.facebook.com` Unified Login) or **`instagram_business_manage_insights`** (for `graph.instagram.com` Instagram Login). **`instagram_manage_insights` is now configured in the Unified Login dashboard setup, but is NOT yet App Review approved and has NOT yet been verified through an actual API request.**
2. **Account Eligibility Gate:** Strictly **Instagram Professional** accounts (**Business** and **Creator**) — Personal accounts cannot authenticate or return Insights.
3. **Metric Naming Standard (`AD-008`):** Query **`views`** rather than deprecated `impressions` or `plays`.
4. **`>= 100` Follower Threshold (`AC-AUD-01`):** `follower_count` time series, `online_followers`, and `audience_demographics` (age/gender/country/city, demographics capped at top `45` entries) return empty datasets for accounts below `100` followers — backend must return `availability_status = 'insufficient_followers'`.
5. **Retention Limits:** Standard Media/Account Insights retain up to **2 years**; `online_followers` is a rolling ~30-day window requiring periodic snapshots (`media_performance_history`).

---

## 4. Proposed `Module 13` — Comment-to-DM Automation Permission & Webhook Requirements

Preserved strictly as an **additive future module** (`not` altering `Modules 1–12`):

| Requirement Category | Meta Technical & Policy Specification (`developers.facebook.com`) | Status |
| :--- | :--- | :---: |
| **Permissions** | **`instagram_manage_comments`** (read/moderate comments + subscribe to `comments` / `live_comments` webhooks) + **`instagram_manage_messages`** (send Private Replies/DMs + subscribe to `messages` webhooks). Both require **Meta App Review (`Advanced Access`)** for external SaaS users. | **Selected** *(Unreviewed)* |
| **Webhooks (`HTTPS` Verified)** | Public HTTPS callback supporting `GET` `hub.verify_token` / `hub.challenge` verification and `POST` HMAC-SHA256 `X-Hub-Signature-256` payload validation before processing events. Required fields: `comments` (and optional `live_comments`) + `messages`. | **Pending Setup** |
| **Private Reply Window & Limit** | Triggered from a webhook `comment_id`: **maximum `1` Private Reply per comment**, sent strictly within **`7` days** of comment creation (or **only during active live broadcast** for `live_comments`). | Policy Constraint |
| **24-Hour Messaging Window** | Sending a Private Reply delivers to the commenter's Inbox/Message Requests, **but does NOT open a 24-hour multi-message window**. Further automated DMs are permitted **only for `24` hours after the recipient replies** to the Private Reply (outside special tags/ads rules). | Policy Constraint |
| **Tenant & Anti-Spam Isolation** | Incoming webhook events route strictly by recipient IG Account ID (`entry[].id`) -> verified `social_accounts.owner_user_id` under `creatormitra_app` RLS, with idempotency keys (`comment_id`) and per-creator cooldowns/opt-outs. | Design Spec *(Not Started)* |
