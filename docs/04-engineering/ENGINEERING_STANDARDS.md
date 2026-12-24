# CreatorMitra — Engineering Standards & AI Agent Governance

**Document ID:** `CM-ENG-003`  
**Phase:** Phase 2 — Project Foundation  
**Primary References:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Section 20), [`PRODUCT_CHARTER.md`](../00-project-management/PRODUCT_CHARTER.md), [`DESIGN_SYSTEM.md`](../05-design/DESIGN_SYSTEM.md)  
**Status:** Phase 2 Baseline

---

## 1. Mandatory Rules for Engineers & AI Coding Agents (`BP-S20`)

1. Do not begin feature implementation without reviewing the relevant architecture, schema, and API contract docs.
2. Check existing modules/components before creating new ones; avoid duplicate components or duplicate business logic.
3. Do not install unnecessary dependencies (`TECH_STACK.md`).
4. Never present `synthetic_demo` or `user_upload` data as live `meta_api` Insights (`FR-DASH-02`, `FR-DATA-07`).
5. Never commit secrets, tokens, raw datasets, or `.env` files into source control.
6. Avoid fixed-width UI layouts; enforce responsive fluid grids across `320px`–`1920px+` (`NFR-RESP-01`).
7. Optimize API requests (use TanStack Query caching/deduplication; avoid redundant client fetches).
8. Keep database queries efficient (use indexes, pagination, eager loading/joins—zero N+1 queries).
9. Implement explicit loading, empty, and error states on every UI view.
10. Verify mobile, tablet, and desktop layouts (`320px`, `375px`, `768px`, `1024px`, `1440px`, `1920px`).
11. Type checking (`tsc`, Python typing) and linting must pass cleanly before commit/PR.
12. Write and run automated tests (`TEST_PLAN.md`) for every new endpoint, calculation, or flow.
13. Verify production builds (`next build`, Docker container build) succeed without errors.
14. Pass Security (`SECURITY.md`) and Performance (`PERFORMANCE.md`) checks.
15. Never break existing passing features or silently alter approved requirements (`PRD.md`, `DD-001`).

---

## 2. Repository & Code Organization Conventions

- **Paths & Config:** Use relative paths or centralized config (`PROJECT_ROOT` / environment settings); never hardcode local machine paths.
- **Modular Monolith Boundaries:** Routers (`api/`) → Services (`services/`) → Repositories (`repositories/`) → ORM (`models/`).
- **Design System Adherence (`DD-001`):** Use semantic CSS variables from `DESIGN_SYSTEM.md` (`Light Mode` only in MVP, no theme toggle, selective gradients only, `Geist` + `Inter`, WCAG 2.1 AA, keyboard navigation).
- **Git Discipline:** Small, phase-scoped PRs mapped to `MASTER_ROADMAP.md`; never commit `data/raw/`, `ml/artifacts/`, or local `.env` files.
