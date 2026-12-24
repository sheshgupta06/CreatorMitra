# CreatorMitra — AI Growth Strategy Architecture (Milestone 5)

**Status:** Implemented (Backend + Isolated PostgreSQL + Next.js Frontend)  
**Module Scope:** Blueprint Module 7 — AI Growth Strategy Engine  
**Alembic Revision:** `0006_ai_growth_strategy` (local/test head; live Supabase untouched at `0003`)

## 1. Architectural Overview

The AI Growth Strategy Engine converts verified Creator Intelligence outputs (Engagement, Content Performance, Growth Trend, Content Categories, Posting Patterns, and Creator Score) plus optional Audience Insights into:

1. **Versioned Strategy Snapshots** (`growth_strategies` + immutable `growth_strategy_versions`)
2. **Evidence-Backed Prioritized Recommendations** across 8 rule categories (`growth_recommendations`)
3. **Personalized Reel, Carousel, and Post Ideas** (`generated_content_ideas`)
4. **Trackable 7-Day Action Plans & 30-Day Growth Roadmaps** (`action_plans` + `action_plan_tasks`)
5. **Creator Feedback Loops** (`recommendation_feedback`)

```mermaid
flowchart LR
    CS["CreatorService & AudienceService"] --> CTX["StrategyAnalysisContext (Sanitized, Zero-PII)"]
    INT["IntelligenceService.get_overview()"] --> CTX
    CTX --> REC["Deterministic Recommendation Engine (8 Categories)"]
    REC --> PLAN["Realistic 7-Day & 30-Day Action Planner"]
    CTX --> AI["AIProviderProtocol (Gemini / OpenAI / Deterministic)"]
    AI --> VAL["Pydantic Validation & Virality-Guarantee Guardrails"]
    VAL -->|"Valid Structured JSON"| NAR["AI-Refined Strategy & Ideas (ai_generated)"]
    VAL -->|"Timeout / HTTP / Schema Error / Unconfigured"| FB["Deterministic Fallback Narrative & Ideas (deterministic_fallback)"]
    NAR --> DB[("PostgreSQL RLS Tables (0006_ai_growth_strategy)")]
    FB --> DB
    REC --> DB
    PLAN --> DB
    DB --> UI["Next.js /growth-strategy Workspace"]
```

## 2. Core Engineering & Honesty Invariants

1. **Never Fabricate Metrics or AI Origin:**
   - Every `GrowthStrategyVersion` and `GeneratedContentIdea` records `generation_mode` (`ai_generated` or `deterministic_fallback`) and `ai_provider` (`gemini`, `openai`, or `deterministic`).
   - Whenever deterministic fallback executes, `fallback_reason` explicitly records why external AI was not used.
2. **No Virality or Follower Guarantees:**
   - `validation.py` strips hyperbolic virality promises and follower count guarantees from AI outputs before persistence.
   - `KPIBenchmarkItem` records measured current baselines and directional targets without numeric follower promises.
3. **Provenance & Permission Isolation:**
   - Strategies anchor cleanly to `(owner_user_id, creator_profile_id, source_type)` (`uq_growth_strategies_profile_source`).
   - Cross-source mixing returns `422 PROVENANCE_ISOLATION_VIOLATION`.
   - `public_research` profiles never invoke `AudienceService` or access private `AudienceInsights` (`reach`, `saves`, `total_interactions` stay `NULL`).
4. **Tenant Isolation & Row-Level Security:**
   - Every table in Migration `0006_ai_growth_strategy` includes `owner_user_id`, inline `ENABLE ROW LEVEL SECURITY`, Data API role revocations (`PUBLIC`, `anon`, `authenticated`), and `creatormitra_app` owner policies bound to `app.current_user_id()`.
5. **Untrusted Text Sanitization:**
   - Captions, bios, detected niches, and focus goals pass through `sanitize_untrusted_text()` to strip control characters and enforce bounded excerpts inside structured prompts.

## 3. Code Organization

- **AI Abstraction:** [provider.py](../../backend/app/modules/ai_engine/provider.py)
- **Domain Models & Schemas:** [models.py](../../backend/app/modules/growth_strategy/models.py), [schemas.py](../../backend/app/modules/growth_strategy/schemas.py)
- **Decision & Planning Engines:**
  - [context_builder.py](../../backend/app/modules/growth_strategy/engine/context_builder.py)
  - [recommendation_engine.py](../../backend/app/modules/growth_strategy/engine/recommendation_engine.py)
  - [action_planner.py](../../backend/app/modules/growth_strategy/engine/action_planner.py)
  - [content_ideas.py](../../backend/app/modules/growth_strategy/engine/content_ideas.py)
  - [validation.py](../../backend/app/modules/growth_strategy/engine/validation.py)
  - [strategy_generator.py](../../backend/app/modules/growth_strategy/engine/strategy_generator.py)
- **Persistence, Service, API & Migration:**
  - [repository.py](../../backend/app/modules/growth_strategy/repository.py)
  - [service.py](../../backend/app/modules/growth_strategy/service.py)
  - [router.py](../../backend/app/modules/growth_strategy/router.py)
  - [0006_ai_growth_strategy.py](../../backend/migrations/versions/0006_ai_growth_strategy.py)
- **Frontend Integration:**
  - [growth-strategy-types.ts](../../frontend/src/lib/growth-strategy-types.ts)
  - [growth-strategy-api.ts](../../frontend/src/lib/growth-strategy-api.ts)
  - [page.tsx](../../frontend/src/app/growth-strategy/page.tsx)
