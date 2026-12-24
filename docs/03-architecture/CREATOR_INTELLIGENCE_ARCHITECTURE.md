# CreatorMitra — Creator Intelligence Engine Architecture (Milestone 4)

- **Document Role:** Modular Intelligence Pipeline, Provenance Isolation & Architecture Specification
- **Stack:** FastAPI, Pydantic 2, SQLAlchemy 2, PostgreSQL (`creatormitra_app` RLS), pure Python stdlib analyzers
- **Companion Documents:** [CREATOR_INTELLIGENCE_FORMULAS.md](./CREATOR_INTELLIGENCE_FORMULAS.md), [CREATOR_INTELLIGENCE_API_SPEC.md](./CREATOR_INTELLIGENCE_API_SPEC.md), [CREATOR_INTELLIGENCE_IMPLEMENTATION_REPORT.md](../04-engineering/CREATOR_INTELLIGENCE_IMPLEMENTATION_REPORT.md)

---

## 1. Architectural Boundaries

The Creator Intelligence Engine transforms normalized, provenance-tagged creator records ([CREATOR_DATA_MODEL.md](./CREATOR_DATA_MODEL.md)) into explainable intelligence without external LLM dependencies, fabricated metrics, or cross-tenant / cross-provenance mixing:

1. **Repository (`repository.py`):** Queries `CreatorProfile`, `CreatorMedia`, `MediaMetrics`, and `PerformanceHistory` strictly scoped by `owner_user_id` under `creatormitra_app` PostgreSQL RLS (`app.current_user_id`) and a single validated `source_type`.
2. **Orchestration Service (`service.py`):** Validates date filters (`start_date <= end_date`), isolates provenance (`422 PROVENANCE_ISOLATION_VIOLATION` on mismatch), converts ORM models into immutable pure dataclasses (`ProfileAnalysisInput`, `MediaAnalysisInput`, `PerformancePointInput`), strips private insight fields (`reach`, `saves`, `total_interactions`) whenever `source_type == 'public_research'`, and invokes the 6 independent analyzers.
3. **Pure Deterministic Analyzers (`analyzers/*.py`):** Zero FastAPI, SQLAlchemy, or network dependencies. All arithmetic guards division by zero (`followers_count == 0`, `reach == 0`), omits SQL `NULL` fields rather than zero-padding, and surfaces sample coverage and limitations.
4. **API Layer (`router.py`):** Exposes 7 authenticated `GET /api/v1/intelligence/*` endpoints using `get_active_principal_and_db` (active DB principal verification + transaction-local tenant RLS).

---

## 2. Mermaid Architecture Diagram

```mermaid
flowchart LR
    Client["Next.js 15 Client (HttpOnly Cookies + Typed intelligenceApi)"] -->|"GET /api/v1/intelligence/*"| Proxy["Next.js /api/v1 Proxy"]
    Proxy --> AuthDep["FastAPI get_active_principal_and_db (JWT + DB Active Check + RLS)"]
    AuthDep --> Router["intelligence/router.py (7 Endpoints)"]
    Router --> Service["IntelligenceService (Provenance + Date Guards)"]
    Service --> Repo["IntelligenceRepository (owner_user_id + Single Source)"]
    Repo --> PG[("PostgreSQL RLS Tables: creator_profiles, creator_media, media_metrics, performance_history")]

    Service -->|"Immutable Dataclasses"| A["Engagement Analyzer"]
    Service --> B["Content Performance Analyzer"]
    Service --> C["Growth Analyzer"]
    Service --> D["Category Analyzer (Deterministic Rules)"]
    Service --> E["Posting Pattern Analyzer"]
    A & B & C & D & E --> F["Creator Score Analyzer (0-100 Heuristic)"]
    F --> Out["Typed Pydantic Response + Provenance + Explainability"]
```

---

## 3. Module File Layout

```text
backend/app/modules/intelligence/
    __init__.py
    schemas.py
    repository.py
    service.py
    router.py
    analyzers/
        __init__.py
        common.py
        engagement.py
        content_performance.py
        growth.py
        categories.py
        posting_patterns.py
        creator_score.py
```

---

## 4. Non-Negotiable Data & Provenance Invariants

- **No Zero-Padding:** `None`/`NULL` metrics remain `None` in every intermediate average, trend, and JSON response.
- **No Unverified Claims:** Best posting times require `n >= 10` posts with intra-day timestamps and multi-window support; follower growth requires `>= 2` real `PerformanceHistory.followers_count` snapshots; `CreatorScore` requires `n >= 3` posts and `>= 40%` active dimension weight.
- **Provenance Separation:** Default workspace calls evaluate private channels (`instagram_api` > `user_upload`); `synthetic_demo` and `public_research` run only when explicitly targeted or requested by `creator_id`/`source_type` and never mix inside one analysis run.
