# CreatorMitra — Creator Intelligence API Specification (Milestone 4)

- **Router:** [intelligence/router.py](../../backend/app/modules/intelligence/router.py) mounted under `/api/v1` in [api/v1/router.py](../../backend/app/api/v1/router.py)
- **Frontend Client:** [intelligence-types.ts](../../frontend/src/lib/intelligence-types.ts) & [intelligence-api.ts](../../frontend/src/lib/intelligence-api.ts)
- **Authentication & Isolation:** All endpoints require an authenticated active principal (`401` if unauthenticated). Every query enforces `creatormitra_app` PostgreSQL RLS and `owner_user_id` scoping (`404 CREATOR_PROFILE_NOT_FOUND` on cross-tenant IDs).

---

## 1. Shared Query Parameters & Validation Errors

| Parameter | Type | Description |
| :--- | :--- | :--- |
| `creator_id` | `UUID` *(optional)* | Explicit owned `CreatorProfile.id`; omits to resolve primary private profile (`instagram_api` > `user_upload`). |
| `source_type` | `user_upload \| synthetic_demo \| instagram_api \| public_research` *(optional)* | Must match target profile provenance (`422 PROVENANCE_ISOLATION_VIOLATION` on mismatch). |
| `start_date`, `end_date` | `YYYY-MM-DD` *(optional)* | Inclusive UTC date filter (`422 INVALID_DATE_RANGE` when `start_date > end_date`). |
| `page`, `page_size` | `int` *(optional)* | Available on paginated endpoints (`/content-performance`, `/growth`, `/content-categories`). |

---

## 2. Endpoints

| Method & Path | Pagination | Response Schema | Purpose |
| :--- | :--- | :--- | :--- |
| `GET /api/v1/intelligence/overview` | — | `IntelligenceOverviewResponse` | Unified intelligence bundle combining profile metadata + all 6 analyzers + `explainability` + `provenance`. |
| `GET /api/v1/intelligence/engagement` | — | `EngagementAnalysisResponse` | Follower/reach engagement rates, All/Post/Reel breakdowns, per-item metrics, and consistency score. |
| `GET /api/v1/intelligence/content-performance` | `page` (`>=1`), `page_size` (`1..50`) | `ContentPerformanceResponse` | Top posts/Reels, underperforming items, category & format tables, quartile distribution, and paginated ranked items. |
| `GET /api/v1/intelligence/growth` | `page` (`>=1`), `page_size` (`1..100`) | `GrowthAnalysisResponse` | Real follower history deltas, posting cadence trends, engagement trends, and paginated trajectory snapshots. |
| `GET /api/v1/intelligence/content-categories` | `page` (`>=1`), `page_size` (`1..50`) | `ContentCategoriesResponse` | Deterministic category classification, category engagement, and Herfindahl/niche consistency scores. |
| `GET /api/v1/intelligence/posting-patterns` | — | `PostingPatternsResponse` | Cadence gaps, weekday & UTC 4h distributions, and strict sample/timestamp-guarded posting window recommendation. |
| `GET /api/v1/intelligence/creator-score` | — | `CreatorScoreResponse` | Weighted heuristic `0–100` score, per-dimension weights & rationales, coverage %, and official-metric disclaimer. |
