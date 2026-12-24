# CreatorMitra — Data Source Audit

**Document ID:** `CM-RES-001`  
**Phase:** Phase 1 — Research & Dataset Validation *(Blueprint Original Phase 1)*  
**Primary References:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Sections 6, 7, 8, 14, 21), [`PRD.md`](../01-product/PRD.md), [`MVP_SCOPE.md`](../01-product/MVP_SCOPE.md)  
**Status:** Phase 1 Audit Report (Pending Human Review)

---

## 1. Executive Summary

This audit validates data availability, licensing, technical feasibility, and provenance boundaries for CreatorMitra prior to Phase 2 architecture and database implementation.

### Key Findings
1. **Local Dataset Repository Is Empty (`d:\CreatorMitra\data/`):** None of the 5 external research datasets listed in Blueprint Section 7 exist locally, nor does the Blueprint specify their URLs, schemas, or licenses. All 5 shortlisted counts (`2,180`, `7,730`, `6,850`, `33,935`, Kaggle) remain **Unverified** and **cannot be assumed available** until actual files are supplied and inspected.
2. **Official Meta APIs Support Professional Accounts Only (With App Review Gating):** Verified Meta developer documentation confirms **Instagram API with Instagram Login** (`graph.instagram.com`) supports **Business and Creator** accounts only (personal accounts are unsupported). Production access for external users requires **Meta App Review (Advanced Access)**; older `impressions` and `plays` metrics are **deprecated** in favor of **`views`**; and `follower_count`, `online_followers`, and `follower_demographics` require **$\ge 100$ followers**.
3. **Meta Content Library Is Prohibited for Commercial Use:** Restricted strictly to vetted not-for-profit academic/scientific research; ineligible for CreatorMitra's SaaS product.
4. **User-Authorized CSV/JSON Uploads Are the Immediate Pre-App-Review Path:** Creator-uploaded CSV/JSON exports (`user_upload`) enable Phase 4–6 analytics & AI Growth Strategy independent of Meta App Review, provided schemas explicitly supply needed metrics (Instagram's native "Download Your Information" JSON alone does **not** include private `reach`, `saves`, or `shares` Insights).
5. **Third-Party Providers Are Unvetted & Unneeded for Creator-First MVP:** With Creator Discovery deferred to Phase 11 (`PD-001`), no paid scraping or aggregator provider should be integrated in MVP.

---

## 2. Local Workspace Inspection

- **Inspected Path:** `d:\CreatorMitra\data\`
- **Result:** Directory is **empty** (`0` files in `raw/`, `processed/`, `validated/`, `samples/` — subdirectories do not exist yet).
- **Own Test Instagram Account (`BP-S7`):** **Not yet created/connected** in workspace (external dependency owned by Product Owner prior to Phase 7 testing).

---

## 3. Audit of Blueprint Shortlisted Public Datasets (`BP-S7`)

Blueprint Section 7 lists 5 research datasets. Per Blueprint rules (*"Inhe verified dataset counts nahi maana jayega jab tak actual files inspect nahi hoti"*), the 13-point audit cannot complete without the underlying source files/URLs:

| Dataset Name (`BP-S7`) | Blueprint Cited Size | Intended Blueprint Use | Local File / URL Status | 13-Point Audit Status | Blocking Gaps |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Coding Influencers** | `2,180` *(Unverified)* | Profile & niche research | Not in `data/`; no URL/source in Blueprint | **Unverified / Missing** | Source URL, file format, actual count, schema, 20-sample check, license/commercial rights |
| **Instagram Posts** | `7,730` *(Unverified)* | Caption & post analysis | Not in `data/`; no URL/source in Blueprint | **Unverified / Missing** | Source URL, date range, freshness, PII check, metric columns, license |
| **Instagram Reels** | `6,850` *(Unverified)* | Reel content & performance research | Not in `data/`; no URL/source in Blueprint | **Unverified / Missing** | Source URL, whether views/saves/reach exist, duration availability, license |
| **Influencer Dataset** | `33,935` *(Unverified)* | Large-scale creator research | Not in `data/`; no URL/source in Blueprint | **Unverified / Missing** | Source URL, duplicates, niche diversity, commercial redistribution rights |
| **Kaggle Instagram Dataset** | `To verify` | Historical analysis & EDA | Not in `data/`; specific Kaggle slug not named | **Unverified / Missing** | Exact Kaggle dataset identifier, license (e.g., CC0/MIT vs. NC/unknown), schema |

### Phase 1 Impact on Blueprint Dataset Rule
- **Determination:** Zero public research datasets are verified at this time (`RSK-03`).
- **Action Required (`UD-08`):** Product Owner must either supply the exact dataset URLs/files for 13-point validation in Phase 1b, or confirm proceeding to Phase 2 using **Creator CSV/JSON Uploads (`user_upload`) + Own Test Instagram Account (`meta_api`) + clearly labeled `synthetic_demo` fixtures** without relying on external benchmark datasets.

---

## 4. Official Instagram & Meta API Audit (`BP-S5B`, `BP-S6B`, `FR-IG-*`, `FR-AUD-*`)

All findings below are verified against official Meta for Developers documentation (`developers.facebook.com`).

### 4.1 Supported API Architecture & Authentication
- **API Platform:** **Instagram API with Instagram Login** (`graph.instagram.com`) allows Instagram **Professional accounts (Business & Creator)** to authenticate directly via Instagram credentials without requiring a linked Facebook Page. *(Legacy Facebook-Login Instagram Graph API via `graph.facebook.com` also exists.)*
- **Personal Accounts:** **Not supported.** Personal Instagram accounts cannot grant API access for media insights or analytics (the legacy Basic Display API was deprecated).
- **Verified Relevant Scopes (Instagram API with Instagram Login):**
  - `instagram_business_basic` — Core prerequisite; reads profile info and media objects for Business/Creator accounts.
  - `instagram_business_manage_insights` — Reads account-level and media-level Insights.
- **Access Levels & App Review Gating:**
  - **Standard Access (Development Mode):** Available immediately for accounts holding a direct role (Admin/Developer/Tester) on the Meta Developer App.
  - **Advanced Access (Production):** Mandatory **Meta App Review** (and Business Verification where required by Meta) before external Creator users can authenticate and pull Insights (`RSK-01`).
- **Token Lifecycle & Rate Limits:**
  - Short-lived User Access Token exchanges for a **long-lived token valid up to 60 days** (requires refresh/reconnect handling per `FR-IG-03`, `FR-IG-04`).
  - Business Use Case (BUC) rate limit is typically **200 API calls per user/token per hour**, monitored via `X-Business-Use-Case-Usage` headers (`429` throttling on excess).

### 4.2 Verified Available vs. Deprecated vs. Restricted Fields & Metrics

| Data Category | Verified Available Fields / Metrics | Deprecated / Replaced | Restrictions, Thresholds & Unverified Items |
| :--- | :--- | :--- | :--- |
| **Profile (`IG User`)** | Basic profile metadata via `instagram_business_basic` | — | Account-level `follower_count` Insights series requires **$\ge 100$ followers**. |
| **Media Objects (`IG Media`)** | `id`, `caption`, `media_type` (`IMAGE`, `VIDEO`, `CAROUSEL_ALBUM`), `shortcode`, `timestamp`, `like_count`, `comments_count`, `media_url`, `thumbnail_url`, `permalink` | — | **`media_product_type`** (`FEED`, `STORY`, `REELS`, `AD`) is documented primarily under Facebook Login IG Media docs; exact field parity on `graph.instagram.com` must be tested in Phase 7 with `Own Test Account`. **`video_duration`** read availability on `IG Media` is **unverified** in official read reference summaries (`FR-CONT-03` must keep duration optional). |
| **Media & Account Insights** | `views` (unified view count), `reach`, `saved`, `shares` / reposts, `total_interactions` / `engagement`, `profile_views`, `follows_and_unfollows` | **`impressions`** and **`plays`** (`clips_replays_count`, etc.) are **DEPRECATED** and replaced by **`views`** | Requesting `impressions` on post-July 2, 2024 media returns errors. Standard Insights retention is **up to 2 years** (Stories expire after 24h unless highlighted). |
| **Audience Insights (`FR-AUD-*`)** | `follower_demographics`, `reached_audience_demographics`, `engaged_audience_demographics` (breakdowns: `age`, `gender`, `country`, `city`); `online_followers` (activity hours) | — | **Strict $\ge 100$ follower/audience minimum** (returns empty/error below threshold). Location breakdowns capped at **top 45** cities/countries; `online_followers` typically limited to a **rolling ~30-day window**. Sums may not equal total followers due to privacy/identifiability rules. |
| **External / Other Creators' Data** | Not available via Instagram Login scopes | — | Instagram API with Instagram Login accesses **only the authenticated user's own** professional account. |

### 4.3 Meta Content Library Assessment (`BP-S7`)
- **Verified Policy (`transparency.meta.com`):** Meta Content Library & Content Library API require independent vetting (e.g., CASD/ICPSR) and restrict eligibility strictly to **accredited not-for-profit academic and public-interest research institutions**. **Commercial SaaS, product development, and for-profit use are strictly prohibited.**
- **Decision:** Permanently **Excluded** as a CreatorMitra data source.

---

## 5. User-Authorized Uploads Audit (`user_upload`, `FR-DATA-02`, `FR-DATA-03`)

| Upload Type | What Data It Actually Provides | Missing / Limited Data | Verdict for MVP |
| :--- | :--- | :--- | :--- |
| **Instagram Official "Download Your Information" JSON Export** | Machine-readable JSON of user's own posted media (`caption`, `timestamp`, local media path), outgoing comments (`post_comments.json`), outgoing likes, and follower/following lists with timestamps. | **Does NOT contain private Creator Insights** (`reach`, `views`, `saves`, `shares`, `follower_demographics`). | **Partially Useful** — Useful for historical caption/posting-frequency/topic/hook-text analysis (`Module 3` & `Module 4`), **insufficient** for `Module 5` reach/save-rate analytics. |
| **CreatorMitra Standardized CSV / JSON Import Template** | Creator-supplied tabular export (e.g., metrics exported manually from Instagram Insights/tools) mapping to canonical schema: `post_id`/`url`, `timestamp`, `media_type`, `caption`, `views`, `reach`, `likes`, `comments`, `shares`, `saves`. | Depends on what the creator exports; optional columns (`reach`, `saves`, `video_duration`) may be null. | **Primary Pre-OAuth MVP Source** — Enables end-to-end Phase 4–6 analytics & AI Strategy whenever fields are supplied, with missing metrics cleanly marked `Unavailable` (`FR-PERF-03`). |

---

## 6. Third-Party Data Providers Audit (`BP-S7`)

Blueprint Section 7 lists 10 potential paid providers: `Bright Data`, `Apify`, `Modash`, `HypeAuditor`, `Phyllo`, `ScrapeCreators`, `HikerAPI`, `EnsembleData`, `CreatorDB`, `SociaVault`.

- **Meta ToS Finding:** Instagram Terms of Use and Automated Data Collection Terms prohibit unauthorized scraping/crawling (`RSK-03`, `RSK-10`). Purchasing scraped data carries downstream privacy (GDPR/CCPA) and ToS risk unless the vendor uses authorized/compliant collection.
- **Category Breakdown:**
  - *Authorized Creator-OAuth Middleware (`Phyllo`):* Overlaps with direct Meta OAuth already planned in Phase 7; adds recurring vendor cost without solving Meta permission requirements.
  - *Creator Discovery / Influencer Databases (`Modash`, `HypeAuditor`, `CreatorDB`):* Primarily serve **Creator Discovery (Module 10)**, which is **deferred to Phase 11** (`PD-001`).
  - *Scraping-Oriented APIs (`Bright Data`, `Apify`, `ScrapeCreators`, `HikerAPI`, `EnsembleData`, `SociaVault`):* High Meta ToS / commercial-reuse risk; unverified terms and pricing.
- **Phase 1 Recommendation:** **Do NOT integrate any paid third-party provider in the Creator-First MVP (Phases 1–9).** Re-evaluate authorized providers only if Phase 11 (`Creator Discovery`) requires vetted public creator discovery data.

---

## 7. Synthetic & Demo Data Governance (`synthetic_demo`)

Because live Meta App Review takes time and new users arrive before connecting/uploading data, **`synthetic_demo` data** is required in MVP strictly for:
1. **Onboarding Preview Mode:** Letting new creators explore Dashboard, Profile Intelligence, Content Analyzer, Performance Analytics, and AI Growth Strategy with a clearly labeled sample creator dataset (`FR-DASH-02`).
2. **Automated Testing & UI Verification:** Deterministic fixtures for Pytest, Playwright responsive checks (`320px`–`1920px`), and Lighthouse performance gates.

**Mandatory Isolation Rules (`BP-S4 Mod 1`, `BP-S14`, `BP-S20 #4`):**
- Every demo record must carry `source_type = synthetic_demo`.
- UI must render a persistent, unmistakable **"Demo Data — Connect Instagram or Upload Data for Real Insights"** banner/badge (`AC-DATA-04`).
- `synthetic_demo` records must never merge into `meta_api` or `user_upload` calculations, nor enter future Phase 10 ML training datasets.

---

## 8. Feature Feasibility Matrix (Creator-First MVP)

| Module / Requirement | Required Data Inputs | Primary Source(s) in MVP | Feasibility Status | Constraints & Graceful Degradation Rule |
| :--- | :--- | :--- | :--- | :--- |
| **Platform Auth** (`FR-AUTH-*`) | Email, password hash, Google OAuth profile | Internal / Google OAuth | **Fully Feasible** | Independent of Meta API (`PD-002` / `AD-002`). |
| **CSV/JSON Ingestion & Provenance** (`FR-DATA-01`–`07`) | Structured creator/post CSV or JSON | `user_upload` (plus future `public_dataset` if audited) | **Fully Feasible** | Strict schema validation + mandatory provenance tags. |
| **Module 1 — Dashboard** (`FR-DASH-*`) | Profile summary, media counts, available KPIs, AI recs | `user_upload`, `meta_api` (Ph 7), `synthetic_demo` | **Fully Feasible** | Missing private metrics (`reach`, `saves`) display `Unavailable`; demo badge mandatory. |
| **Module 3 — Profile Intelligence** (`FR-PROF-*`) | Username, bio, recent captions/topics | `user_upload`, `meta_api` (Ph 7) | **Fully Feasible** | Works from text/bio/caption data alone via rule/LLM analysis. |
| **Module 4 — Content Analyzer** (`FR-CONT-*`) | Captions, hashtags, timestamps, media type, optional duration | `user_upload`, `meta_api` (Ph 7) | **Feasible (Text/Metadata)** | Hook/CTA analysis uses **caption/text** in MVP v1 (spoken audio hooks deferred with Whisper per `PD-004`). `video_duration` analyzed **only** when provided. |
| **Module 5 — Performance Analytics** (`FR-PERF-*`) | `views`, `reach`, `likes`, `comments`, `shares`, `saves` | `user_upload` (if columns supplied), `meta_api` (Ph 7) | **Feasible (Conditional on Fields)** | Use **`views`** (not deprecated `plays`/`impressions`). Engagement Rate by Reach & Save Rate computed **only** when `reach > 0`; otherwise `Unavailable` (`AC-PERF-01`). |
| **Module 7 — AI Growth Strategy** (`FR-STRAT-*`, `FR-AI-*`) | `analysis_reports` from Modules 3–5 | Derived from `user_upload` / `meta_api` | **Fully Feasible** | Framed as data-based hypotheses; quality scales with richness of uploaded/connected metrics. |
| **Module 2 — Instagram Connect** (`FR-IG-*`) | Meta Developer App, Business/Creator IG account, OAuth `code` | Official Meta OAuth (`graph.instagram.com`) | **Gated by Meta App Review** | Dev Mode works immediately for app testers (`Own Test Account`); external Creators require **Meta App Review (Advanced Access)** + Business Verification if requested. Personal IG accounts unsupported. |
| **Module 6 — Audience Insights** (`FR-AUD-*`) | `follower_demographics`, `reached/engaged_audience_demographics`, `online_followers` | `meta_api` (Ph 7, `instagram_business_manage_insights`) | **Conditional / Restricted** | Requires **Meta App Review** + **$\ge 100$ followers** + Business/Creator account; top 45 locations only. Must display availability/eligibility notice when empty (`AC-AUD-01`). |
| **Module 8 — AI Reel Studio v1** (`FR-REEL-*`) | Creator niche, profile analysis, top topics, user text/metadata prompt | Internal `analysis_reports` + Gemini/OpenAI | **Fully Feasible** | Text/metadata generation only (`PD-004`); FFmpeg/Whisper video transcription deferred. |
| **Module 11 — MCP Integration** (`FR-MCP-*`) | Authenticated user context + Modules 3–8 backend services | FastAPI services over Streamable HTTP | **Feasible (Ph 9)** | Tools wrapping `get_reel_insights` / `get_account_insights` inherit the user's Meta connection/upload availability; return clear unavailable status if IG is disconnected. |
| **Module 12 — Admin & Data Mgmt** (`FR-ADM-*`) | `users`, `data_sources`, `data_import_jobs`, error & AI cost logs | Internal PostgreSQL / Celery | **Fully Feasible** | Full operational visibility without exposing encrypted tokens. |
| **Modules 9, 10 & Custom ML** (`FR-CAL-01`, `FR-DISC-01`, `FR-ML-01`) | Calendar items, multi-creator public dataset, large labeled history | Deferred | **Deferred (Phases 10–11)** | Not part of Creator-First MVP (`PD-001`, `AD-004`). |

---

## 9. Unresolved Phase 1 Questions Requiring Human Input

- **`UD-08` Shortlisted Public Datasets Disposition:** Since `d:\CreatorMitra\data/` is empty and no URLs/licenses were provided for the 5 Blueprint Section 7 datasets, will you supply specific dataset files/URLs for a Phase 1b 13-point audit, or proceed to Phase 2 relying on `user_upload` + `Own Test Instagram Account` + `synthetic_demo`?
- **`UD-09` Own Test Instagram Account Readiness:** Do you have (or will you create) an Instagram **Creator or Business** test account (ideally with $\ge 100$ followers if testing `online_followers` / `follower_demographics`) and a **Meta Developer App** configured for Phase 7 validation?
- **`UD-10` Instagram Login vs. Dual Facebook Login Fallback:** Should Phase 7 target **Instagram API with Instagram Login** (`graph.instagram.com`) exclusively (simpler creator UX, no Facebook Page required), or also support Facebook Login (`graph.facebook.com`) if any specific Insights/Business Discovery field requires it? *(Verify empirically with Own Test Account before Phase 7 coding.)*
