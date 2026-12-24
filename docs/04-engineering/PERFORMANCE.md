# CreatorMitra — Performance & Scalability Engineering Specification

**Document ID:** `CM-ENG-004`  
**Phase:** Phase 2 — Project Foundation  
**Primary References:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Section 16), [`PRD.md`](../01-product/PRD.md) (`NFR-PERF-01`–`03`, `UD-04`), [`ARCHITECTURE.md`](../03-architecture/ARCHITECTURE.md)  
**Status:** Phase 2 Baseline

---

## 1. Frontend Core Web Vitals & Optimization (`BP-S16`, `NFR-PERF-01`–`02`)

| Metric | Production Target | Verification Method |
| :--- | :--- | :--- |
| **LCP** (Largest Contentful Paint) | `<= 2.5 seconds` | Lighthouse / PageSpeed on production build |
| **INP** (Interaction to Next Paint) | `<= 200 milliseconds` | Lighthouse / Playwright interaction timing |
| **CLS** (Cumulative Layout Shift) | `<= 0.1` | Lighthouse / explicit skeleton & image dimensions |

- **Mandatory Frontend Patterns:** Server Components by default; Client Components only for interactive leaves; `next/image` for media optimization; `next/dynamic` lazy loading for `Recharts` and heavy studio editors; pagination on media/audit tables; TanStack Query deduplication.

---

## 2. Backend, Database & Worker Performance Rules (`NFR-PERF-03`)

- **Async I/O:** Use `async def` FastAPI routes with async SQLAlchemy + `httpx.AsyncClient` for non-blocking I/O.
- **Database Efficiency:** Connection pooling tuned to container/RDS limits; composite indexes on `(owner_user_id, source_type)`, `(creator_profile_id, published_at DESC)`, and `(media_id, snapshot_date)`; explicit `LIMIT`/`OFFSET` or keyset pagination (`max page_size = 100`).
- **Redis Caching:** Cache read-heavy dashboard overview and latest `analysis_reports` summaries per `(owner_user_id, source_scope)` with explicit invalidation upon new `ingestion`, `analytics`, or `meta_sync` completion.
- **Non-Blocking Long Jobs:** CSV/JSON parsing, Pandas analysis, AI Strategy/Reel Studio LLM calls, and Meta API syncing execute strictly on Celery workers—never blocking HTTP request threads.

---

## 3. Proposed Quantitative Latency & Timeout Targets *(Pending Sign-Off — `UD-04`)*

| Operation | Proposed Target / Limit | Status |
| :--- | :--- | :--- |
| Standard authenticated read API (`p95`) | `<= 300 ms` (cached) / `<= 800 ms` (uncached DB query) | Proposed (`UD-04`) |
| CSV/JSON upload `202 Accepted` enqueue | `<= 1,500 ms` (excluding client upload transfer) | Proposed (`UD-04`) |
| Celery `ai_jobs` provider timeout | `30–45s` per attempt, max `2` retries + configured fallback | Proposed (`UD-04`) |
| Auth / AI / MCP rate-limit thresholds | Defined per endpoint tier in Phase 3/6/9 security config | Pending (`UD-04`) |
