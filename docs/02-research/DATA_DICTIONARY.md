# CreatorMitra — Data Dictionary

**Document ID:** `CM-RES-002`  
**Phase:** Phase 1 — Research & Dataset Validation *(Blueprint Original Phase 1)*  
**Primary References:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Sections 6, 8, 14), [`DATA_SOURCE_AUDIT.md`](./DATA_SOURCE_AUDIT.md), [`PRD.md`](../01-product/PRD.md)  
**Status:** Phase 1 Logical Data Dictionary (Pre-Schema Design)

---

## 1. Purpose & Scope

This document defines CreatorMitra's **logical entities, canonical field names, data provenance attributes, source-availability mappings, and metric calculation rules**. Physical PostgreSQL DDL, indexes, foreign keys, and Alembic migrations will be specified in **Phase 2** (`docs/03-architecture/DATABASE_SCHEMA.md`).

---

## 2. Mandatory Data Provenance Standard (`BP-S6`, `BP-S14`, `FR-DATA-05`)

Every ingested profile, media, insight, and snapshot record **must** retain provenance metadata so public research, user uploads, synthetic demos, and live private Meta Insights can never be conflated:

| Field Name | Type | Required | Allowed Values / Format | Description |
| :--- | :--- | :--- | :--- | :--- |
| `source_type` | Enum / String | **Yes** | `meta_api`, `public_dataset`, `paid_provider`, `user_upload`, `synthetic_demo` | Authoritative origin classification (`BP-S14`). |
| `source_id` | String / UUID | **Yes** | Foreign reference to `data_sources.id` or `data_import_jobs.id` | Identifies exact dataset, upload job, or Meta connector instance. |
| `collected_at` | Timestamp (UTC) | **Yes** | ISO-8601 UTC (`YYYY-MM-DDTHH:MM:SSZ`) | Exact UTC timestamp when record was fetched or ingested. |
| `license_reference` | String | Conditional | URL / license ID (e.g., `meta_platform_terms`, `user_authorized_export`, `CC0-1.0`) | Mandatory for `public_dataset` and `paid_provider`; records usage rights. |
| `data_freshness` | String / Timestamp | **Yes** | E.g., `real_time_sync`, `snapshot_24h`, `static_import` + `source_updated_at` | Indicates staleness/recency of underlying observation. |
| `owner_user_id` | UUID | Conditional | Reference to `users.id` (nullable **only** for shared `public_dataset`/`synthetic_demo` fixtures) | Enforces strict single-tenant user isolation (`FR-AUTH-06`). |

---

## 3. Canonical Logical Entities (`BP-S14` — 19 Planned Entities)

### 3.1 Identity, Access & Connected Accounts (MVP Active)

| Entity | MVP Phase | Purpose | Core Logical Attributes |
| :--- | :--- | :--- | :--- |
| **`users`** | Phase 3 | CreatorMitra platform accounts (`BP-S5A`) | `id`, `email` (unique), `password_hash` (nullable for Google-only), `auth_provider` (`email` / `google`), `is_email_verified`, `is_active`, `created_at`, `updated_at` |
| **`user_roles`** | Phase 3 | RBAC role assignments (`BP-S3`) | `id`, `user_id`, `role` (`creator`, `admin`; `brand` deferred to Phase 11), `assigned_at` |
| **`social_accounts`** | Phase 7 | Connected Instagram accounts | `id`, `owner_user_id`, `platform` (`instagram`), `ig_user_id`, `username`, `account_type` (`business` / `creator`), `connection_status` (`connected`, `expired`, `revoked`, `disconnected`), `granted_scopes[]`, `last_synced_at`, `created_at`, `updated_at` |
| **`oauth_tokens`** | Phase 7 | Encrypted Meta OAuth credentials (`BP-S5B`) | `id`, `social_account_id`, `encrypted_access_token`, `token_type`, `expires_at`, `revoked_at`, `created_at`, `updated_at` *(Never logged or exposed in APIs)* |

### 3.2 Creator Profiles, Media & Performance (MVP Active)

| Entity | MVP Phase | Purpose | Core Logical Attributes |
| :--- | :--- | :--- | :--- |
| **`creator_profiles`** | Phases 4–7 | Normalized creator bio/niche snapshot | `id`, `owner_user_id`, `social_account_id` (nullable for uploads/demos), `username`, `display_name`, `bio`, `followers_count` (nullable), `following_count` (nullable), `media_count` (nullable), `detected_niche`, `detected_category`, + **Provenance Fields** |
| **`media`** | Phases 4–7 | Normalized posts & Reels | `id`, `owner_user_id`, `creator_profile_id`, `external_media_id` (nullable for non-API uploads), `shortcode` (nullable), `media_type` (`IMAGE`, `VIDEO`, `CAROUSEL_ALBUM`), `media_product_type` (`FEED`, `REELS`, `STORY`, `AD`, nullable), `caption`, `hashtags[]`, `permalink` (nullable), `video_duration_seconds` (nullable — optional!), `published_at` (UTC), + **Provenance Fields** |
| **`media_insights`** | Phases 4–7 | Latest available metric snapshot per media item | `id`, `media_id`, `owner_user_id`, `views` (nullable; replaces deprecated `plays`/`impressions`), `reach` (nullable), `likes` (nullable), `comments` (nullable), `shares` (nullable), `saves` (nullable), `total_interactions` (nullable), `engagement_rate_by_reach` (nullable), `save_rate` (nullable), `metric_source_notes`, + **Provenance Fields** |
| **`media_performance_history`** | Phases 4–7 | Date-wise longitudinal snapshots (`BP-S6B`) | `id`, `media_id`, `owner_user_id`, `snapshot_date` (UTC date), `views`, `reach`, `likes`, `comments`, `shares`, `saves`, `total_interactions` (all nullable per source), + **Provenance Fields** |
| **`audience_insights`** | Phase 7 | Eligible audience demographics & activity | `id`, `social_account_id`, `owner_user_id`, `metric_name` (`follower_demographics`, `reached_audience_demographics`, `engaged_audience_demographics`, `online_followers`), `breakdown_type` (`age`, `gender`, `country`, `city`, `hour`), `breakdown_json` (JSONB), `availability_status` (`available`, `insufficient_followers`, `permission_missing`), `period`, + **Provenance Fields** |

### 3.3 Intelligence, AI Generation & Operations (MVP Active)

| Entity | MVP Phase | Purpose | Core Logical Attributes |
| :--- | :--- | :--- | :--- |
| **`analysis_reports`** | Phase 5 | Profile, content & performance analysis output | `id`, `owner_user_id`, `creator_profile_id`, `source_scope` (`meta_api` / `user_upload` / `synthetic_demo`), `profile_analysis_json`, `content_patterns_json`, `performance_summary_json`, `data_completeness_flags`, `generated_at` |
| **`ai_recommendations`** | Phase 6 | AI Growth Strategy hypotheses (`BP-S9`) | `id`, `owner_user_id`, `analysis_report_id`, `provider` (`gemini` / `openai`), `model_name`, `content_gaps_json`, `recommendations_json`, `weekly_plan_json`, `input_tokens`, `output_tokens`, `estimated_cost_usd`, `latency_ms`, `status`, `created_at` |
| **`content_ideas`** | Phase 8 | AI Reel Studio v1 structured outputs (`BP-S9`) | `id`, `owner_user_id`, `analysis_report_id` (nullable), `topic_prompt`, `idea_title`, `hook_text`, `script_text`, `caption_text`, `hashtags[]`, `cta_text`, `voiceover_instructions`, `format_suggestion`, `provider`, `model_name`, `input_tokens`, `output_tokens`, `estimated_cost_usd`, `created_at` |
| **`data_sources`** | Phase 4 | Registry of datasets, uploads & connectors | `id`, `name`, `source_type` (`meta_api`, `public_dataset`, `paid_provider`, `user_upload`, `synthetic_demo`), `origin_url`, `license_reference`, `audit_status` (`pending`, `verified`, `rejected`), `record_count_verified`, `notes`, `created_at` |
| **`data_import_jobs`** | Phase 4 | Async CSV/JSON/API ingestion job logs | `id`, `owner_user_id`, `data_source_id`, `file_format` (`csv`, `json`, `api_sync`), `status` (`queued`, `processing`, `completed`, `failed`), `rows_total`, `rows_accepted`, `rows_rejected`, `error_summary_json`, `started_at`, `completed_at` |
| **`mcp_audit_logs`** | Phase 9 | Security & audit log for MCP tool calls | `id`, `owner_user_id`, `tool_name`, `client_identifier`, `request_status` (`allowed`, `denied`, `error`), `latency_ms`, `error_code`, `invoked_at` *(Never store raw tokens or secrets)* |

### 3.4 Deferred Entities (`BP-S14` — Reserved, Not Active in MVP v1)

| Entity | Target Phase | Reason Deferred |
| :--- | :--- | :--- |
| **`video_analysis`** | Post-v1 (`PD-004`) | FFmpeg/Whisper audio/video transcription deferred until separately validated. |
| **`content_calendar`** | Phase 11 (`PD-001`) | Module 9 Content Calendar deferred to Phase 11. |
| **`model_registry`** | Phase 10 (`AD-004`) | Custom ML models deferred until sufficient verified data exists. |
| **`model_predictions`** | Phase 10 (`AD-004`) | Custom ML prediction outputs deferred to Phase 10. |

---

## 4. Field Availability Matrix by Data Source

Shows exactly which fields are reliably obtainable from each source (`Y` = Available, `C` = Conditional/Optional, `N` = Not Available):

| Canonical Field | Meta API (`meta_api`) | Creator CSV/JSON Template (`user_upload`) | Official IG JSON Export (`user_upload`) | Public Research Datasets (`public_dataset`) |
| :--- | :---: | :---: | :---: | :---: |
| `username` / `bio` | **Y** (`instagram_business_basic`) | **C** (if included) | **C** (profile metadata) | *Unverified* (`UD-08`) |
| `followers_count` | **C** (Insights series requires $\ge 100$ followers) | **C** | **N** (lists only, no insight history) | *Unverified* |
| `caption` / `hashtags` / `published_at` | **Y** | **Y** (required in upload template) | **Y** | *Unverified* |
| `media_type` | **Y** (`IMAGE`, `VIDEO`, `CAROUSEL_ALBUM`) | **Y** | **C** | *Unverified* |
| `media_product_type` (`REELS`/`FEED`) | **C** *(Verify `graph.instagram.com` parity in Ph 7)* | **C** | **C** | *Unverified* |
| `video_duration_seconds` | **C** *(Unverified on `IG Media` read; optional)* | **C** | **N** | *Unverified* |
| `likes` / `comments` | **Y** (`like_count`, `comments_count`) | **C** | **N** (gives *outgoing* user likes, not post counts) | *Unverified* |
| `views` | **Y** (`instagram_business_manage_insights`; replaces `plays`/`impressions`) | **C** | **N** | *Unverified* |
| `reach` / `saves` / `shares` | **Y** (`instagram_business_manage_insights`, Business/Creator only) | **C** | **N** | **N** (private Insights never public) |
| `follower_demographics` / `online_followers` | **C** (Requires $\ge 100$ followers; top 45 cities/countries) | **N** | **N** | **N** |

---

## 5. Canonical Metric Formulas & Null/Guard Rules (`BP-S8`, `FR-PERF-02`, `FR-PERF-03`)

Every computed metric stores or links its definition and `source_type`. **Zero/missing denominators never fabricate `0%` or estimates.**

| Metric Name | Exact Formula (`BP-S8`) | Unit | Required Inputs | Missing / Zero Guard (`AC-PERF-01`) |
| :--- | :--- | :--- | :--- | :--- |
| **`Average Views (Reels)`** | $\frac{\sum \text{views}_{\text{reels}}}{\text{count}(\text{reels with views})}$ | `views / reel` | `views` on $\ge 1$ Reel | If `count == 0` or `views` missing on all Reels $\rightarrow$ `null` (`Unavailable`). |
| **`Engagement Rate by Reach`** | $\frac{\text{likes} + \text{comments} + \text{shares} + \text{saves}}{\text{reach}} \times 100$ | `%` (`0.00`–`100.00+`) | `reach > 0` plus available interaction components | If `reach` is `null` or `<= 0`, or all interaction fields are `null` $\rightarrow$ `null` (`Unavailable`). Partial interaction availability (e.g., `shares` missing in CSV) must record which components were included in `metric_source_notes`. |
| **`Save Rate`** | $\frac{\text{saves}}{\text{reach}} \times 100$ | `%` | `saves` (non-null) and `reach > 0` | If `saves` is `null` OR `reach` is `null` / `<= 0` $\rightarrow$ `null` (`Unavailable`). |

---

## 6. Data Validation & Hygiene Rules (`BP-S7`, `BP-S14`, `FR-DATA-02`)

1. **Timestamps:** All timestamps normalized to UTC ISO-8601 at ingestion.
2. **Non-Negative Counts:** `views`, `reach`, `likes`, `comments`, `shares`, `saves`, `followers_count` must be integers $\ge 0$ (or `null` when unavailable).
3. **Deduplication Key:** Within a single `owner_user_id` + `source_type`, `media` rows deduplicate by `external_media_id` (when present) or deterministic `(published_at, shortcode/caption_hash)` composite key.
4. **No Cross-Pipeline Mixing:** Queries powering `Connected Creator Analytics` filter strictly on `source_type = 'meta_api'` (or user-scoped `user_upload` explicitly labeled as uploaded data), never pulling `public_dataset` or `synthetic_demo` rows into private KPI cards.
5. **PII Minimization:** Store only creator-level public/authorized profile & aggregated audience counts; do not ingest or store third-party commenter PII or raw follower lists from exports.
