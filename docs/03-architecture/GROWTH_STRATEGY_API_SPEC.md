# CreatorMitra — Growth Strategy API Specification (`/api/v1/growth-strategy`)

**Router Implementation:** [router.py](../../backend/app/modules/growth_strategy/router.py)  
**Contracts:** [schemas.py](../../backend/app/modules/growth_strategy/schemas.py)

All endpoints require an authenticated active CreatorMitra principal (`get_active_principal_and_db`), enforce PostgreSQL RLS via `app.current_user_id()`, and protect mutations with `verify_csrf_request` (`Origin`/`Referer` + double-submit `X-CSRF-Token`).

## Endpoint Summary

| Method | Path | CSRF | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/v1/growth-strategy/generate` | Required | Generate & persist next immutable strategy version (`201`) |
| `GET` | `/api/v1/growth-strategy` | N/A | Retrieve latest active strategy for owner's profile |
| `GET` | `/api/v1/growth-strategy/{strategy_id}` | N/A | Retrieve specific strategy or `?version_number=N` |
| `GET` | `/api/v1/growth-strategy/recommendations` | N/A | Paginated recommendations filtered by `category`, `priority` |
| `GET` | `/api/v1/growth-strategy/content-ideas` | N/A | Paginated content ideas filtered by `format_type`, `content_category` |
| `POST` | `/api/v1/growth-strategy/content-ideas/generate` | Required | Generate & store additional Reel/Carousel/Post ideas (`201`) |
| `GET` | `/api/v1/growth-strategy/action-plan` | N/A | Active `7_day` and/or `30_day` action plans & tasks |
| `PATCH` | `/api/v1/growth-strategy/tasks/{task_id}` | Required | Update task `status` (`pending`, `in_progress`, `completed`, `skipped`) |
| `POST` | `/api/v1/growth-strategy/recommendations/{recommendation_id}/feedback` | Required | Upsert creator feedback (`helpful`, `status`, optional `comment`) |

## Provenance & Error Codes

- `401 UNAUTHENTICATED`: Missing or invalid access cookie/token.
- `403 CSRF_ORIGIN_MISMATCH` / `403 CSRF_TOKEN_INVALID`: Missing/mismatched `Origin`/`Referer` or double-submit CSRF header/cookie on `POST` or `PATCH`.
- `404 CREATOR_PROFILE_NOT_FOUND` / `404 GROWTH_STRATEGY_NOT_FOUND` / `404 ACTION_TASK_NOT_FOUND` / `404 GROWTH_RECOMMENDATION_NOT_FOUND`: Resource absent or owned by a different tenant.
- `422 PROVENANCE_ISOLATION_VIOLATION`: Caller requested a `source_type` that conflicts with target `creator_profile`.
- `422 INVALID_DATE_RANGE`: `start_date > end_date`.

## Route Ordering Guarantee

Static GET sub-routes (`/recommendations`, `/content-ideas`, `/action-plan`) are registered prior to `/growth-strategy/{strategy_id}` so path matching never misinterprets static segment names as UUID parameters.
