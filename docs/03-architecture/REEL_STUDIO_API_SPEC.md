# CreatorMitra — AI Reel Studio API Specification (`/api/v1/reel-studio`)

**Router Implementation:** [router.py](../../backend/app/modules/reel_studio/router.py)  
**Schemas:** [schemas.py](../../backend/app/modules/reel_studio/schemas.py)

All 14 routes require an authenticated active principal (`get_active_principal_and_db`), operate inside PostgreSQL RLS transactions bound to `app.current_user_id()`, and enforce `verify_csrf_request` (`Origin`/`Referer` + `X-CSRF-Token`) on every mutation (`POST`, `PUT`, `PATCH`, `DELETE`).

## Endpoint Catalog

| Method | Endpoint | CSRF | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/reel-studio/ideas/generate` | Required | Generate niche-specific Reel ideas & optionally save project/assets |
| `POST` | `/api/v1/reel-studio/hooks/generate` | Required | Generate 6 opening hook styles without engagement bait |
| `POST` | `/api/v1/reel-studio/scripts/generate` | Required | Generate full duration-aligned script, scenes, voiceover & CTA |
| `POST` | `/api/v1/reel-studio/captions/generate` | Required | Generate 5 caption variants (`include_emojis` optional) & CTAs |
| `POST` | `/api/v1/reel-studio/hashtags/generate` | Required | Generate Broad, Niche & Topic-Specific hashtag groups |
| `POST` | `/api/v1/reel-studio/scenes/generate` | Required | Generate standalone timed Scene Plan & clean Voiceover script |
| `POST` | `/api/v1/reel-studio/repurpose` | Required | Transform owned `CreatorMedia`, `ReelProject`, or creator text |
| `GET` | `/api/v1/reel-studio/projects` | N/A | Search/filter private Content Library + live `StudioDashboardStats` |
| `POST` | `/api/v1/reel-studio/projects` | Required | Save a manually created or edited Reel Studio project |
| `GET` | `/api/v1/reel-studio/projects/{project_id}` | N/A | Retrieve saved project detail and revision history |
| `PATCH` | `/api/v1/reel-studio/projects/{project_id}` | Required | Edit script JSON, update metadata, or archive/restore project |
| `DELETE` | `/api/v1/reel-studio/projects/{project_id}` | Required | Delete owned project & cascaded revisions/assets (`204`) |
| `GET` | `/api/v1/reel-studio/brand-voice` | N/A | Retrieve persisted creator Brand Voice or profile-derived defaults |
| `PUT` | `/api/v1/reel-studio/brand-voice` | Required | Create or update creator Brand Voice preferences |

## Authorization & Provenance Guarantees

- Cross-tenant access to `creator_id`, `source_media_id`, `source_project_id`, or `project_id` fails closed with `404` under both ORM `owner_user_id` filters and PostgreSQL `creatormitra_app` RLS policies.
- Conflicting `source_type` overrides return `422 PROVENANCE_ISOLATION_VIOLATION`.
- Public-research creator profiles omit private `AudienceInsights` automatically inside `ReelStudioService._build_context()`.

