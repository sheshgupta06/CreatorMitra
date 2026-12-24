# CreatorMitra — Product Charter

**Document ID:** `CM-PM-001`  
**Phase:** Phase 0 — Documentation Foundation  
**Primary Reference:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf)  
**Status:** Baseline Draft (Phase 0)

---

## 1. Purpose & Authority

This Charter establishes the governance, scope authority, engineering principles, and delivery discipline for **CreatorMitra** (*"Your Creator Growth Partner"*).

- **Primary Product Truth:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (28 pages) is the authoritative baseline reference.
- **Documentation-First Rule:** Application code, database schemas, and dependency installations must not proceed ahead of approved architecture, dataset validation, and specification artifacts.
- **No Uncontrolled AI Code Generation:** Per Blueprint Section 20, AI coding agents operate strictly under documented architecture, quality gates, and human review.

---

## 2. Project Identity & Scope Summary

| Attribute | Confirmed Definition (Source) |
| :--- | :--- |
| **Project Name** | CreatorMitra (`BP-S24 #1`, `BP-S28`) |
| **Tagline** | Your Creator Growth Partner (`BP-S28`) |
| **Category** | AI-Powered Creator Intelligence & Growth Platform (`BP-Cover`) |
| **Development Approach** | Modular Monolith + Asynchronous Workers (`BP-Cover`, `BP-S12`, `BP-S24 #12–13`) |
| **Phase 0 MVP Strategy** | **Creator-First MVP** (`Approved Decision #1`): Core Creator, Dashboard, Analytics, AI Growth Strategy, and AI Reel Studio v1 (text/metadata). Brand/Marketer role, Creator Discovery, and Content Calendar are deferred to **Phase 11**. |
| **Primary Stack** | Next.js (App Router, TypeScript) + FastAPI (Python) + PostgreSQL + Redis/Celery + AWS S3 (`BP-S12`, `BP-S24 #11`) |

---

## 3. Non-Negotiable Engineering & Product Guardrails

Derived from Blueprint Sections 1, 5, 6, 11, 14, 17, 20, 24, and 28, plus Phase 0 Approved Decisions:

1. **Intelligence Over Generic Generation:** CreatorMitra is an analytics-backed Creator Intelligence Platform, not a standalone caption/script generator (`BP-S1`, `BP-S24 #2`). Recommendations are **data-based hypotheses**, never guaranteed viral outcomes (`BP-S1`).
2. **Auth Separation:** CreatorMitra platform authentication and Instagram OAuth are strictly separate systems (`BP-S5`, `BP-S24 #3`). Instagram passwords are never collected or stored (`BP-S4 Mod 2`, `BP-S5B`, `BP-S24 #4`).
3. **Official Meta APIs Only:** All live Instagram connections use official Meta OAuth and permitted Meta APIs (`BP-S5B`, `BP-S24 #5`). No Meta API capabilities, permissions, or approval outcomes may be assumed or invented.
4. **Strict Data Provenance & Isolation:** Public creator research (`public_dataset`, `paid_provider`, `user_upload`) and private connected Insights (`meta_api`) must remain strictly separated in storage, computation, and UI (`BP-S6`, `BP-S14`, `BP-S24 #6`). Public likes/comments must never be labeled as private reach-based Insights (`BP-S6`). Demo/synthetic data (`synthetic_demo`) must be clearly distinguished from real account data (`BP-S4 Mod 1`, `BP-S15`, `BP-S20 #4`).
5. **No Fabricated Metrics:** Metrics are calculated only when required underlying data exists; every metric retains its calculation definition and source (`BP-S4 Mod 5`, `BP-S8`, `BP-S17`).
6. **Dataset Verification Before Use:** Shortlisted datasets must pass the 13-point validation checklist (including license and commercial reuse verification) before ingestion or model use (`BP-S7`, `BP-S24 #7`).
7. **Analytics + Rules + Configurable LLM First:** v1 uses Pandas, NumPy, rule-based analytics, and configurable Gemini/OpenAI provider abstraction (`BP-S8`, `BP-S9`, `BP-S24 #8`, `Approved Decision #5`). Custom ML training waits until sufficient verified data exists (`BP-S10`, `BP-S24 #9`).
8. **AI Reel Studio v1 Boundary:** MVP v1 uses text and metadata-based generation; FFmpeg/Whisper video transcription is deferred until separately validated (`Approved Decision #4`).
9. **MCP as Agent-Facing Layer:** MCP Server exposes authorized FastAPI backend services using per-user authenticated context and audit logs—never replacing backend business logic and never using a shared global Instagram token (`BP-S11`, `BP-S17`, `BP-S24 #10`).
10. **Modular Monolith Start:** Do not introduce microservices or Kubernetes at project inception (`BP-S12`, `BP-S24 #13`).
11. **Built-In Quality & Security:** Mobile responsiveness (`320px`–`1920px+`), Core Web Vitals, WCAG 2.1 AA contrast, keyboard navigation, security controls, automated testing, and monitoring are baseline requirements (`BP-S16`, `BP-S17`, `BP-S19`, `BP-S20`, `BP-S24 #14–16`, `DD-001`).
12. **Approved Visual Identity (`DD-001`):** CreatorMitra uses an original Instagram-inspired light-first creator analytics design system (`Light Mode` only in MVP, semantic CSS variables ready for future Dark Mode, selective brand gradient usage, `Geist` + `Inter`), superseding the dark SaaS color palette in Blueprint Section 15 (`CreatorMitra_Blueprint.pdf` remains unmodified as historical reference).

---

## 4. Governance, Roles & Decision Authority

| Role | Responsibility |
| :--- | :--- |
| **Product Owner / Human Decision Maker** | Approves MVP boundaries, resolves open decisions (`UD-*`), prioritizes roadmap phases, owns Meta Developer App & legal/compliance sign-off. |
| **Engineering / Architecture Lead (Human + AI Agents)** | Authors specifications, enforces quality gates (`Responsive`, `Performance`, `Code Quality`, `Functional`, `Security`), verifies all external APIs and dataset audits. |
| **Phase Gate Rule** | A phase or feature is complete only when its deliverables, acceptance criteria, and automated/manual verification checks pass (`BP-S20`). |

---

## 5. Documentation Architecture (Numbered Folder Convention)

Per `Approved Decision #2`, project documentation uses the existing 8-folder structure (rejecting the flat layout shown in Blueprint Section 18):

| Folder | Domain |
| :--- | :--- |
| `docs/00-project-management/` | Charter, Master Roadmap, Risk Register, Tasks & Governance |
| `docs/01-product/` | Blueprint PDF, Vision, PRD, MVP Scope, Personas, Stories, Acceptance Criteria |
| `docs/02-research/` | Dataset Audit (`DATA_SOURCE_AUDIT.md`), Data Dictionary (`DATA_DICTIONARY.md`), Domain Research |
| `docs/03-architecture/` | System Architecture, Tech Stack, Database Schema, API/MCP Specs, ML Roadmap, ADRs |
| `docs/04-engineering/` | Engineering Standards, Test Plan, Performance Specs |
| `docs/05-design/` | User Flows (`USER_FLOWS.md`), Responsive Design, UI/UX Specs |
| `docs/06-deployment/` | Deployment Architecture, CI/CD, Runbooks |
| `docs/07-meta-integration/` | Verified Meta OAuth/API Specs, App Review & Security/Compliance Controls |

---

## 6. Cross-References

- Product Vision: [`PRODUCT_VISION.md`](../01-product/PRODUCT_VISION.md)
- Product Requirements: [`PRD.md`](../01-product/PRD.md)
- MVP Boundaries: [`MVP_SCOPE.md`](../01-product/MVP_SCOPE.md)
- Design System: [`DESIGN_SYSTEM.md`](../05-design/DESIGN_SYSTEM.md)
- Decisions Log (`DD-001`): [`DECISIONS.md`](../03-architecture/DECISIONS.md)
- Master Roadmap: [`MASTER_ROADMAP.md`](./MASTER_ROADMAP.md)
- Risk Register: [`RISK_REGISTER.md`](./RISK_REGISTER.md)
