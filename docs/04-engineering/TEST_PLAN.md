# CreatorMitra — Testing Strategy & Quality Gate Plan

**Document ID:** `CM-ENG-002`  
**Phase:** Phase 2 — Project Foundation  
**Primary References:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Sections 19 & 20), [`ACCEPTANCE_CRITERIA.md`](../01-product/ACCEPTANCE_CRITERIA.md), [`API_SPEC.md`](../03-architecture/API_SPEC.md)  
**Status:** Phase 2 Baseline

---

## 1. Testing Pyramid & Tooling (`BP-S19`)

| Layer | Tooling | Scope & Verification Targets |
| :--- | :--- | :--- |
| **Backend Unit & Service Tests** | `Pytest` (+ `pytest-asyncio`, `httpx`) | Analytics formulas (`Average Views`, `Engagement Rate by Reach`, `Save Rate`), `Unavailable`/`null` zero-reach guards (`AC-PERF-01`), CSV/JSON schema validators, PII stripping, AI provider abstraction & Pydantic output parsing (`AC-AI-01`–`03`). |
| **Backend Integration & Isolation Tests** | `Pytest` + Test PostgreSQL / Redis | Alembic migrations up/down, Auth/RBAC (`403` on Admin routes for Creators), **cross-user isolation** (`User A` cannot read/mutate `User B` records, `AC-AUTH-04`), provenance separation (`synthetic_demo` vs `user_upload` vs `meta_api`), Celery async job lifecycle. |
| **Meta OAuth & API Contract Tests** | `Pytest` (mocked Meta HTTPX) + `Own Test Account` (Dev Mode in Ph 7) | OAuth `state` CSRF rejection (`AC-IG-01`), token encryption at rest (`AC-IG-02`), `views` metric handling (no deprecated `plays`/`impressions`), `<100` follower graceful degradation (`AC-AUD-01`), `429` rate-limit backoff. |
| **Frontend Component & E2E Tests** | `Playwright` (+ TypeScript `tsc`, ESLint) | Signup/Login/Reset flows, CSV/JSON upload flow, Dashboard demo vs. real provenance badges, loading/empty/error states, **keyboard navigation** (`Tab`, `focus-visible`, ARIA), **responsive layout checks across `320px`, `375px`, `768px`, `1024px`, `1440px`, `1920px`**. |
| **API & MCP Contract Verification** | `Postman` / OpenAPI tests + **MCP Inspector** | All `/api/v1/*` contracts (`API_SPEC.md`) + all 12 Phase 9 MCP tools over Streamable HTTP (`AC-MCP-01`–`03`). |
| **Performance, Contrast & Load Gates** | `Lighthouse` / `PageSpeed`, axe/contrast checks, load test | Core Web Vitals (`LCP <= 2.5s`, `INP <= 200ms`, `CLS <= 0.1`), WCAG 2.1 AA contrast (`AC-UX-04`), API latency & Celery queue throughput (Phase 12). |

---

## 2. CI/CD Automated Gate Policy

Every Pull Request into `main` must pass GitHub Actions automated checks before merge:
1. Frontend: `tsc --noEmit`, linter, production `next build`, Playwright smoke/responsive checks.
2. Backend: Python linting/type-check, `pytest` unit + integration + user-isolation suite.
3. Security: Secret-scanning check (`zero secrets in repo`), dependency vulnerability scan.
4. **No Phase Exit Without Evidence:** A phase is complete only when corresponding `AC-*` items in [`ACCEPTANCE_CRITERIA.md`](../01-product/ACCEPTANCE_CRITERIA.md) and all 5 Blueprint Quality Gates pass.
