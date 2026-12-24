# CreatorMitra — MCP Server Specification

**Document ID:** `CM-ARC-006`  
**Phase:** Phase 2 Specification → **Implemented in Phase 9** (`MASTER_ROADMAP.md`)  
**Primary References:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Section 11, Section 17), [`PRD.md`](../01-product/PRD.md) (`FR-MCP-01`–`04`), [`API_SPEC.md`](./API_SPEC.md)  
**Status:** Phase 2 Contract Baseline (Implementation Deferred to Phase 9)

---

## 1. Architecture & Transport (`BP-S11`)

- **SDK & Transport:** Official **Python MCP SDK** exposed via **Streamable HTTP** (`/mcp`).
- **Thin Agent Interface Rule (`BP-S11`):** MCP Server is strictly an agent-facing adapter delegating into FastAPI `services/`. It must never duplicate business logic, issue raw DB queries, or bypass service-layer authorization.
- **Zero Global Instagram Token Rule (`BP-S17`):** Every MCP call executes strictly inside the authenticated Creator's own `owner_user_id` context and that user's own `meta_api` / `user_upload` records.

---

## 2. MVP MCP Tools (`12` Authorized Creator Tools — `BP-S11`)

| # | Tool Name | Underlying Backend Service | Behavior When Data/IG Unavailable |
| :---: | :--- | :--- | :--- |
| 1 | `get_instagram_profile` | `intelligence` / `instagram` | Returns connected/uploaded profile summary + `source_type`; clear error if none exists |
| 2 | `get_follower_count` | `intelligence` / `instagram` | Returns latest count + `collected_at`; returns `unavailable` if missing or `<100` series |
| 3 | `get_instagram_media` | `intelligence` | Paginated media (`caption`, `media_type`, `published_at`, `source_type`) |
| 4 | `get_reel_insights` | `intelligence` | Returns `views`, `reach`, `likes`, `comments`, `shares`, `saves`, rates where available |
| 5 | `get_account_insights` | `intelligence` | Account-level reach/views/growth trends with `source_type` |
| 6 | `get_top_performing_posts` | `intelligence` | Top posts/Reels ranked by specified available metric (`views`, `likes`, `engagement_rate_by_reach`) |
| 7 | `calculate_engagement_rate` | `intelligence` | Applies `BP-S8` formula; returns `unavailable` if `reach <= 0` or missing (`AC-PERF-01`) |
| 8 | `analyze_instagram_niche` | `intelligence` | Profile niche, positioning, category & bio optimization output |
| 9 | `analyze_content_strategy` | `ai_engine` (`growth_strategy`) | Content gaps, best topics, consistency & hypothesis recommendations |
| 10 | `generate_reel_ideas` | `reel_studio` | Text/metadata personalized Reel ideas grounded in creator analysis |
| 11 | `generate_reel_script` | `reel_studio` | Structured hook, 30–45s script, voiceover instructions & CTA |
| 12 | `generate_caption_hashtags` | `reel_studio` | Personalized caption + hashtag suggestions |

*(Future MCP Tools deferred post-MVP per `BP-S11`: `publish_instagram_reel`, `reply_to_comment`, `get_audience_insights`, `compare_content_performance`.)*

---

## 3. Security, Isolation & Audit Controls (`NFR-SEC-02`, `AC-MCP-01`–`03`)

1. **Authentication:** Personal scoped MCP bearer token / OAuth credential issued per Creator from `/mcp-integrations` (revocable anytime; hashed in DB, never stored in plaintext).
2. **Authorization & Context Isolation:** Every tool call resolves `owner_user_id` from the validated token and passes it explicitly to backend repositories—prohibiting cross-user access (`AC-MCP-02`).
3. **Input Validation & Rate Limiting:** Pydantic schema validation on all tool inputs; per-user rate limits enforced via Redis.
4. **Audit Logging:** Every tool invocation writes a record to `mcp_audit_logs` (`owner_user_id`, `tool_name`, `client_identifier`, `request_status`, `latency_ms`, `error_code`, `invoked_at`) without logging raw tokens or PII (`AC-MCP-03`).
5. **Testing Gate:** Verified against **MCP Inspector** over Streamable HTTP before Phase 9 exit (`AC-MCP-01`).
