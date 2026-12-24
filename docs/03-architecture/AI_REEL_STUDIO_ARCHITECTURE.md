# CreatorMitra — AI Reel Studio Architecture (Milestone 6)

**Status:** Implemented (Backend + Isolated PostgreSQL `0007_ai_reel_studio` + Next.js `/reel-studio`)  
**Module Scope:** Blueprint Module 8 — AI Reel Studio  
**Local Alembic Head:** `0007_ai_reel_studio` (live Supabase untouched at `0003`)

## 1. End-to-End Workflow Architecture

The AI Reel Studio transforms verified Creator Context (profile, niche, Brand Voice preferences, Content Categories, Creator Intelligence overview, active Growth Strategy, and eligible Audience Insights) plus a structured Content Brief into persistent, editable, exportable short-form production assets.

```mermaid
flowchart LR
    CTX["Creator Context (Profile + BrandVoice + Intelligence + Growth Strategy)"] --> BRIEF["Content Brief (Topic, Duration 15-60s, EN/HI/Hinglish, Tone)"]
    BRIEF --> ENG["Reel Studio Engines (Ideas, Hooks, Script, Scenes, Captions, Hashtags, Repurpose)"]
    ENG --> AI["Milestone 5 AIProviderProtocol (Gemini / OpenAI / Deterministic)"]
    AI --> VAL["Pydantic v2 Schema Validation + Anti-Bait + Duration Alignment"]
    VAL -->|"Valid JSON"| AI_OUT["ai_generated Content"]
    VAL -->|"Unconfigured / Failure / Invalid JSON"| FB_OUT["deterministic_fallback Content"]
    AI_OUT --> DB[("PostgreSQL RLS 0007: reel_projects, versions, assets, brand_voice, jobs")]
    FB_OUT --> DB
    DB --> UI["Next.js /reel-studio (12 Modular Components + Copy/.txt Export)"]
```

## 2. Core Engineering & Honesty Boundaries

1. **AI Provider Reuse:** Reuses `AIProviderProtocol` and `generate_validated_json()` from [provider.py](../../backend/app/modules/ai_engine/provider.py) without duplicating client credentials or HTTP retry logic.
2. **Honest Provenance & Capability Boundaries:**
   - Every generated project/asset records `generation_mode` (`ai_generated`, `deterministic_fallback`, or `user_edited`), `ai_provider`, `ai_model`, and `fallback_reason`.
   - `VoiceoverScriptSection` cleanly separates spoken narration from camera/visual directions and discloses that CreatorMitra produces narration text only (no fake audio generation).
   - Export/Copy flows explicitly state manual creator review — never claiming automatic Instagram publishing.
3. **Tenant Isolation & Migration `0007_ai_reel_studio`:**
   - Five tenant-owned tables (`creator_brand_voice`, `reel_projects`, `reel_content_versions`, `generated_content_assets`, `content_generation_jobs`) enforce inline `ENABLE ROW LEVEL SECURITY`, Data API revocations, and `creatormitra_app` policies scoped to `app.current_user_id()`.
   - API keys and OAuth tokens are never stored in Reel Studio records.
4. **Prompt Injection & Engagement Bait Defense:**
   - All profile captions, bios, imported post copy, and user briefs are sanitized via `sanitize_untrusted_text()` and wrapped as untrusted JSON data.
   - `strip_misleading_claims_and_bait()` removes guaranteed-virality promises, follower promises, spammy engagement bait, and creator-defined `words_to_avoid`.

## 3. Code Structure

- **Backend:** [models.py](../../backend/app/modules/reel_studio/models.py), [schemas.py](../../backend/app/modules/reel_studio/schemas.py), [repository.py](../../backend/app/modules/reel_studio/repository.py), [service.py](../../backend/app/modules/reel_studio/service.py), [router.py](../../backend/app/modules/reel_studio/router.py), `backend/app/modules/reel_studio/engine/` (`context_builder.py`, `idea_generator.py`, `hook_generator.py`, `script_generator.py`, `caption_generator.py`, `hashtag_generator.py`, `scene_planner.py`, `repurposing.py`, `brand_voice.py`, `validation.py`), and [0007_ai_reel_studio.py](../../backend/migrations/versions/0007_ai_reel_studio.py).
- **Frontend:** [reel-studio/page.tsx](../../frontend/src/app/reel-studio/page.tsx), [reel-studio-types.ts](../../frontend/src/lib/reel-studio-types.ts), [reel-studio-api.ts](../../frontend/src/lib/reel-studio-api.ts), and 12 modular components in `frontend/src/components/reel-studio/`.

