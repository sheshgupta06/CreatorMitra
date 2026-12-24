# CreatorMitra — Creator Data Model Specification (Milestone 3)

- **Document Role:** Normalized PostgreSQL Creator Data Architecture & Provenance Model
- **Migration Revision:** `0005_creator_data_foundation` *(revises `0004_restore_platform_auth`)*
- **Live Supabase Status:** Untouched (`0003_instagram_auth_foundation`; apply `0004` + `0005` only after explicit owner authorization)
- **Primary References:** [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md), [CREATOR_DATA_API_SPEC.md](./CREATOR_DATA_API_SPEC.md), [CREATOR_DATA_FOUNDATION_REPORT.md](../04-engineering/CREATOR_DATA_FOUNDATION_REPORT.md)

---

## 1. Design Principles

1. **Reuse Existing Foundation Entities:** All creator analytics tables anchor directly to existing [core.py](../../backend/app/models/core.py) entities (`users`, `social_accounts`, `data_sources`, `data_import_jobs`) via explicit `UUID` foreign keys without duplicating identity or ingestion tables.
2. **Strict Tenant Isolation & Inline RLS (`REV-04`):** Every tenant table carries `owner_user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE`, enables PostgreSQL `ROW LEVEL SECURITY` inline inside [0005_creator_data_foundation.py](../../backend/migrations/versions/0005_creator_data_foundation.py), revokes all `PUBLIC` / Supabase Data API (`anon`, `authenticated`, `service_role`, `authenticator`) access, and isolates runtime role `creatormitra_app` (`NOBYPASSRLS`) via `owner_user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid`.
3. **Immutable Data Provenance:** All 6 tenant creator tables include `source_type` (`user_upload`, `synthetic_demo`, `instagram_api`, `public_research`), `source_id` (`FK -> data_sources.id ON DELETE RESTRICT`), `external_source_ref`, `collected_at`, `license_reference`, and `data_freshness`.
4. **Never Fabricate Missing Metrics (`NULL`, Not Zero):** All numeric KPI columns (`followers_count`, `following_count`, `media_count`, `views`, `reach`, `likes`, `comments`, `shares`, `saves`, `total_interactions`, `engagement_rate_by_reach`, `save_rate`) allow SQL `NULL` with `>= 0 OR IS NULL` check constraints so unavailable metrics are never padded with `0`.
5. **Strict Separation of Public Research vs Private Instagram Insights:**
   - Database `CHECK` constraints on `media_metrics` and `performance_history` guarantee `source_type != 'public_research' OR (reach IS NULL AND saves IS NULL AND total_interactions IS NULL)`.
   - `audience_insights` enforces `source_type IN ('user_upload', 'synthetic_demo', 'instagram_api')` at database level (`public_research` prohibited).

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ social_accounts : owns
    users ||--o{ data_import_jobs : initiates
    data_sources ||--o{ data_import_jobs : tracks

    users ||--o{ creator_profiles : owns
    social_accounts ||--o{ creator_profiles : links
    data_import_jobs ||--o{ creator_profiles : populates
    data_sources ||--o{ creator_profiles : provenance

    content_categories ||--o{ content_categories : parent_of
    content_categories ||--o{ creator_categories : classifies
    creator_profiles ||--o{ creator_categories : tagged_with
    data_sources ||--o{ creator_categories : provenance

    creator_profiles ||--o{ creator_media : publishes
    data_import_jobs ||--o{ creator_media : imports
    data_sources ||--o{ creator_media : provenance

    creator_media ||--o| media_metrics : latest_snapshot
    data_sources ||--o{ media_metrics : provenance

    creator_profiles ||--o{ performance_history : trends
    creator_media ||--o{ performance_history : item_snapshots
    data_sources ||--o{ performance_history : provenance

    creator_profiles ||--o{ audience_insights : demographics
    social_accounts ||--o{ audience_insights : source_account
    data_sources ||--o{ audience_insights : provenance
```

---

## 3. Normalized Entities (`0005_creator_data_foundation`)

| Table | Module / ORM Model | Primary Key & Uniqueness | Core Purpose |
| :--- | :--- | :--- | :--- |
| **`content_categories`** | [creators/models.py](../../backend/app/modules/creators/models.py) (`ContentCategory`) | `id` (UUID PK), `UNIQUE(slug)`, `UNIQUE(name)` | Shared hierarchical creator taxonomy (`SELECT`-only for `creatormitra_app` under RLS); seeded with `10` baseline categories (`education`, `fitness`, `tech`, `fashion`, `beauty`, `food`, `travel`, `finance`, `entertainment`, `lifestyle`). |
| **`creator_profiles`** | [creators/models.py](../../backend/app/modules/creators/models.py) (`CreatorProfile`) | `id` (UUID PK), `UNIQUE(owner_user_id, source_type, username)` | Tenant-owned creator profile snapshot anchored to `owner_user_id`, optional `social_account_id` / `import_job_id`, nullable follower/media counts, and full provenance. |
| **`creator_categories`** | [creators/models.py](../../backend/app/modules/creators/models.py) (`CreatorCategory`) | `id` (UUID PK), `UNIQUE(creator_profile_id, category_id)`, partial `UNIQUE(creator_profile_id) WHERE is_primary IS TRUE` | Maps `CreatorProfile` to `ContentCategory` tags with optional `confidence_score` (`0..1`) and guarantees at most one primary category per profile. |
| **`creator_media`** | [media/models.py](../../backend/app/modules/media/models.py) (`CreatorMedia`) | `id` (UUID PK), `UNIQUE(creator_profile_id, source_type, dedup_key)`, partial `UNIQUE(owner_user_id, source_type, external_media_id) WHERE external_media_id IS NOT NULL` | Normalized post/Reel record (`IMAGE`, `VIDEO`, `CAROUSEL_ALBUM`; `FEED`, `REELS`, `STORY`, `AD`) preserving caption, hashtags, duration, and publication timestamp. |
| **`media_metrics`** | [media/models.py](../../backend/app/modules/media/models.py) (`MediaMetrics`) | `id` (UUID PK), `UNIQUE(media_id)` | 1:1 latest metrics snapshot per `CreatorMedia` with nullable KPI columns, `availability_notes`, and DB guard blocking private insights on `public_research`. |
| **`performance_history`** | [analytics/models.py](../../backend/app/modules/analytics/models.py) (`PerformanceHistory`) | `id` (UUID PK), partial `UNIQUE(media_id, snapshot_date, source_type) WHERE media_id IS NOT NULL`, partial `UNIQUE(creator_profile_id, snapshot_date, source_type) WHERE media_id IS NULL` | Time-series performance ledger supporting both per-media daily snapshots and profile-level historical snapshots without cross-source contamination. |
| **`audience_insights`** | [audience/models.py](../../backend/app/modules/audience/models.py) (`AudienceInsights`) | `id` (UUID PK), `UNIQUE(creator_profile_id, metric_name, breakdown_type, period, source_type)` | Demographic breakdowns (`age_gender`, `country`, `city`, `online_followers`, `locale`) with explicit `availability_status` (`available`, `insufficient_followers`, `permission_missing`, `unavailable`) and `public_research` barred by constraint. |

---

## 4. Data Source Mapping & Ingestion Persistence

- Domain provenance tags map cleanly to `public.data_sources.source_type` via `PROVENANCE_TO_DATA_SOURCE_TYPE` in [base.py](../../backend/app/models/base.py):
  - `user_upload` -> `user_upload`
  - `synthetic_demo` -> `synthetic_demo`
  - `instagram_api` -> `meta_api`
  - `public_research` -> `public_dataset`
- [IngestionService](../../backend/app/modules/ingestion/service.py) (`POST /api/v1/uploads/import`) persists accepted CSV/JSON batches directly into `creator_profiles`, `creator_media`, `media_metrics`, and `performance_history` within the caller's `creatormitra_app` RLS transaction, keeping missing columns as `NULL` and preserving `import_job_id` + `data_sources.license_reference`.
