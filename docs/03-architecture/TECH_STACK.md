# CreatorMitra — Technology Stack Specification

**Document ID:** `CM-ARC-003`  
**Phase:** Phase 2 — Project Foundation  
**Primary References:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Sections 12, 23, 24), [`ARCHITECTURE.md`](./ARCHITECTURE.md), [`DECISIONS.md`](./DECISIONS.md)  
**Status:** Phase 2 Baseline (No Dependencies Installed Yet)

---

## 1. Confirmed MVP Stack (`BP-S12`, `BP-S24`)

| Layer | Technology | Role in MVP | Deferred / Excluded Notes |
| :--- | :--- | :--- | :--- |
| **Frontend** | Next.js (App Router), TypeScript | SSR/RSC web application & type safety | — |
| **UI & Styling** | Tailwind CSS, `shadcn/ui`, Lucide, `Geist` + `Inter` | Light-first component system (`DD-001`) | No dark-mode toggle in MVP (`DD-001`) |
| **Charts & Motion** | Recharts, Framer Motion | Lazy-loaded analytics visualizations & subtle transitions | — |
| **Client & Server State** | TanStack Query, Zustand | API caching/polling + minimal UI state | — |
| **Backend API** | Python, FastAPI, Pydantic, httpx | Modular Monolith REST APIs, validation & external API clients | No microservices (`AD-001`) |
| **Database & Migrations** | PostgreSQL, SQLAlchemy (async), Alembic | Relational storage, user isolation & versioned migrations | — |
| **Cache & Workers** | Redis, Celery | Caching, rate-limit counters & async task processing | — |
| **Object Storage** | AWS S3 *(or S3-compatible local dev)* | Encrypted/private user-uploaded CSV/JSON archives | Video upload storage deferred (`PD-004`) |
| **Analytics & AI** | Pandas, NumPy, Gemini API, OpenAI API | Rule-based metrics + configurable LLM abstraction (`PD-005`) | Custom ML (`Scikit-learn`, `XGBoost`, `LightGBM`, `BERT`) deferred to Phase 10 (`PD-008`) |
| **MCP Server** | Official Python MCP SDK, Streamable HTTP, MCP Inspector | Phase 9 agent-facing tool interface | 4 Future MCP tools deferred (`BP-S11`) |
| **Video Processing** | — | — | **FFmpeg & Whisper deferred** until separately validated (`PD-004`) |
| **DevOps & Quality** | GitHub, Docker, GitHub Actions, Pytest, Playwright, Postman, Sentry, Lighthouse/PageSpeed | CI/CD, containerization, automated testing & monitoring | No Kubernetes (`AD-001`) |
| **Hosting** | Vercel (Frontend), AWS EC2/ECS + RDS (Backend/DB) | Production split-hosting topology (`BP-S23`) | — |

---

## 2. Stack Governance Rules

1. **No Unapproved Dependencies (`BP-S20 #3`):** Libraries outside this specification require an explicit update in `DECISIONS.md` before installation.
2. **Version Pinning Policy:** Exact runtime/package versions will be locked via lockfiles (`package-lock.json` / `pnpm-lock.yaml`, `pyproject.toml` / `requirements.lock`) only when Phase 2/3 scaffolding installation is explicitly approved.
3. **Separate ML Environment:** Research/Phase 10 ML dependencies remain isolated in [`ml/requirements.txt`](../../ml/requirements.txt) so backend production containers stay lean.
