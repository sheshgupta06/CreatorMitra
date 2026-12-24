# CreatorMitra — Creator Data Foundation API Specification (Milestone 3)

- **Document Role:** Versioned `/api/v1` HTTP Contract & Frontend Type Mapping
- **Security Baseline:** `HttpOnly` JWT access cookie (`cm_access_token`) or `Bearer` token resolved via `get_active_principal_and_db` (active DB user + `creatormitra_app` RLS `app.current_user_id`), double-submit `X-CSRF-Token` on `PATCH` mutations, and strict `owner_user_id` ownership verification (`404` on cross-tenant IDs).
- **Frontend Contracts:** [creator-data-types.ts](../../frontend/src/lib/creator-data-types.ts) & [creator-data-api.ts](../../frontend/src/lib/creator-data-api.ts)
- **Data Model Reference:** [CREATOR_DATA_MODEL.md](./CREATOR_DATA_MODEL.md)

---

## 1. Provenance & Null-Safety Rules Across All Responses

1. Every returned `CreatorProfile`, `CreatorCategory`, `CreatorMedia`, `MediaMetrics`, `PerformanceHistory`, and `AudienceInsights` object includes a nested `provenance` block:
   `{ source_type, source_id, external_source_ref, collected_at, license_reference, data_freshness, is_synthetic, is_public_research }`.
2. Unavailable counts or ratios return JSON `null` (`None`), **never** fabricated `0` values.
3. Mixing incompatible sources (e.g., querying a `user_upload` profile with `?source_type=instagram_api`, or querying `/audience-insights` on a `public_research` profile) fails closed with HTTP `422` (`PROVENANCE_ISOLATION_VIOLATION`).
4. Cross-tenant requests return HTTP `404` (`CREATOR_PROFILE_NOT_FOUND` or `MEDIA_NOT_FOUND`) enforced simultaneously by PostgreSQL RLS and application repository scoping.

---

## 2. Versioned Endpoints

### 2.1 `GET /api/v1/creators/me`
- **Module:** [creators/router.py](../../backend/app/modules/creators/router.py)
- **Auth:** Required (`401` if unauthenticated).
- **Query Params:** `source_type` (`user_upload` | `synthetic_demo` | `instagram_api` | `public_research`, optional). When omitted, selects the owner's primary private profile (`instagram_api` preferred over `user_upload`; never silently defaults to `synthetic_demo` or `public_research`).
- **Response (`200`):** `CreatorProfileDetailResponse` including `categories: CreatorCategoryResponse[]` and `provenance`. Returns `404 CREATOR_PROFILE_NOT_FOUND` if none exists.

### 2.2 `GET /api/v1/creators`
- **Module:** [creators/router.py](../../backend/app/modules/creators/router.py)
- **Auth:** Required.
- **Query Params:** `page` (`>=1`, default `1`), `page_size` (`1..100`, default `20`), `source_type` (optional), `include_synthetic` (`false` default), `include_public_research` (`false` default).
- **Response (`200`):** `CreatorProfileListResponse` (`items`, `pagination`).

### 2.3 `GET /api/v1/creators/{creator_id}`
- **Module:** [creators/router.py](../../backend/app/modules/creators/router.py)
- **Auth:** Required + strict owner isolation (`404` if not found or owned by another user).
- **Response (`200`):** `CreatorProfileDetailResponse`.

### 2.4 `PATCH /api/v1/creators/me`
- **Module:** [creators/router.py](../../backend/app/modules/creators/router.py)
- **Auth & CSRF:** Required + `verify_csrf_request` (`403 CSRF_TOKEN_INVALID` without valid `X-CSRF-Token` / origin).
- **Request Body (`CreatorProfileUpdateRequest`, `extra="forbid"`):** Optional `creator_id`, `source_type`, `display_name`, `bio`, `account_type`, `detected_niche`, `detected_category`, `category_assignments` (`[{ category_id, is_primary, confidence_score }]`, max `1` primary). Provenance fields are immutable.
- **Response (`200`):** Updated `CreatorProfileDetailResponse`.

### 2.5 `GET /api/v1/categories`
- **Module:** [creators/router.py](../../backend/app/modules/creators/router.py)
- **Auth:** Required.
- **Response (`200`):** `ContentCategoryListResponse` listing active `ContentCategory` taxonomy rows.

### 2.6 `GET /api/v1/creators/{creator_id}/media`
- **Module:** [media/router.py](../../backend/app/modules/media/router.py)
- **Auth:** Required + owner isolation on `creator_id` (`404` if missing/foreign).
- **Query Params:** `page`, `page_size` (`1..100`, default `20`), `media_type` (`IMAGE` | `VIDEO` | `CAROUSEL_ALBUM`), `media_product_type` (`FEED` | `REELS` | `STORY` | `AD`), `source_type` (must match `creator_profile.source_type` or returns `422`), `published_after`, `published_before`.
- **Response (`200`):** `CreatorMediaListResponse` with nested nullable `metrics` and `provenance`.

### 2.7 `GET /api/v1/media/{media_id}/metrics`
- **Module:** [media/router.py](../../backend/app/modules/media/router.py)
- **Auth:** Required + owner isolation (`404 MEDIA_NOT_FOUND` / `MEDIA_METRICS_NOT_FOUND`).
- **Response (`200`):** `MediaMetricsDetailResponse` preserving `null` for missing KPIs and masking private insight fields (`reach`, `saves`, `total_interactions`, `engagement_rate_by_reach`, `save_rate`) for `public_research`.

### 2.8 `GET /api/v1/creators/{creator_id}/performance`
- **Module:** [analytics/router.py](../../backend/app/modules/analytics/router.py)
- **Auth:** Required + owner isolation (`404` if missing/foreign).
- **Query Params:** `page`, `page_size` (`1..100`, default `30`), `start_date`, `end_date` (`start_date > end_date` -> `422 INVALID_DATE_RANGE`), `media_id`, `source_type` (`422` if mismatched with profile).
- **Response (`200`):** `PerformanceHistoryResponse` containing non-fabricated `summary` (`null` when no non-null values exist in window), `items`, and `pagination`.

### 2.9 `GET /api/v1/creators/{creator_id}/audience-insights`
- **Module:** [audience/router.py](../../backend/app/modules/audience/router.py)
- **Auth:** Required + owner isolation (`404` if missing/foreign).
- **Query Params:** `page`, `page_size` (`1..100`, default `20`), `breakdown_type` (`age_gender` | `country` | `city` | `online_followers` | `locale`), `metric_name`, `period`, `source_type` (`public_research` rejected with `422 PROVENANCE_ISOLATION_VIOLATION`).
- **Response (`200`):** `AudienceInsightsListResponse` preserving `availability_status` (`available`, `insufficient_followers`, `permission_missing`, `unavailable`).
