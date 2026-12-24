# CreatorMitra — Design System Specification

**Document ID:** `CM-DES-002`  
**Phase:** Phase 0 — Documentation Foundation  
**Design Decision Reference:** [`DD-001`](../03-architecture/DECISIONS.md#dd-001--instagram-inspired-light-first-design-system)  
**Primary Blueprint Reference:** [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Sections 15, 16, 20) — *Color palette superseded by `DD-001`*  
**Status:** Approved (`DD-001`)

---

## 1. Design Philosophy & Brand Direction

CreatorMitra uses an **Instagram-inspired, light-first creator analytics design system**.

- **Professional Analytics Aesthetic:** Clean white canvases, light grey secondary surfaces, crisp white cards, subtle borders and soft shadows, and high-contrast tabular data presentation.
- **Original CreatorMitra Branding:** CreatorMitra must establish an original brand mark, wordmark, and dashboard layout. **Do not** copy Instagram's camera logo, navigation chrome, or interface layout.
- **Readability Over Decoration:** Never sacrifice text legibility, chart clarity, or WCAG 2.1 AA contrast for gradient aesthetics.

---

## 2. Theme Scope & Token Architecture

- **MVP Launch Theme:** **Light Mode only** (`DD-001`).
- **No Theme Toggle in MVP:** Do not implement a user-facing Light/Dark theme switcher in MVP.
- **Dark-Mode-Ready CSS Architecture:** All colors, surfaces, borders, text, and shadows must be defined via **semantic CSS custom properties** (e.g., `--cm-bg-canvas`, `--cm-bg-surface`, `--cm-bg-card`, `--cm-text-primary`, `--cm-border-subtle`) so future Dark Mode support can be added by overriding semantic tokens without refactoring components.

---

## 3. Approved Color System (`DD-001`)

### 3.1 Brand & Accent Colors

| Token Role | Semantic Token | Hex Value | Usage Notes |
| :--- | :--- | :--- | :--- |
| **Brand Purple** | `--cm-brand-purple` | `#833AB4` | Gradient start stop, brand identity, high-contrast accent |
| **Brand Pink** | `--cm-brand-pink` | `#E1306C` | Gradient mid stop, primary interactive highlight |
| **Brand Orange** | `--cm-brand-orange` | `#F77737` | Gradient end stop, warm highlight accent (do not use for small text on `#FFFFFF`) |
| **Brand Blue Accent** | `--cm-brand-blue` | `#405DE6` | Links, focus rings, cool data/selection accent |
| **Primary Brand Gradient** | `--cm-gradient-brand` | `linear-gradient(135deg, #833AB4 0%, #E1306C 50%, #F77737 100%)` | Selective brand/CTA emphasis only (see Section 3.2) |

### 3.2 Selective Gradient Rules

Gradients must be used **strictly selectively**:
- **Permitted Uses:**
  1. Primary CTA buttons (ensuring white foreground text meets WCAG 2.1 AA across button stops or darkens appropriately on hover/active).
  2. Important highlights (e.g., key insight callout border/badge, primary feature spotlight).
  3. Brand identity elements (CreatorMitra logo mark, subtle brand header bar/accent).
  4. Selected navigation states (active sidebar/tab indicator pill or accent bar).
- **Prohibited Uses:**
  - Full-page backgrounds, card interiors, dense analytics tables, secondary buttons, or decorative fills behind body copy/charts.

### 3.3 Neutral & Surface Tokens

| Role | Semantic Token | Hex Value | Typical Usage |
| :--- | :--- | :--- | :--- |
| **Primary Background** | `--cm-bg-canvas` | `#FFFFFF` | Main application canvas and primary reading area |
| **Secondary Surface** | `--cm-bg-surface` | `#F8FAFC` | Sidebar, top bar, secondary workspace panels |
| **Muted Surface** | `--cm-bg-muted` | `#F1F5F9` | Subtle table headers, hover fills, pill backgrounds, skeleton loaders |
| **Card Surface** | `--cm-bg-card` | `#FFFFFF` | KPI cards, chart containers, analytics panels |
| **Subtle Border** | `--cm-border-subtle` | `#E2E8F0` | 1px card borders, dividers, input borders |
| **Primary Text** | `--cm-text-primary` | `#0F172A` | Headings, KPI values, primary body text |
| **Secondary Text** | `--cm-text-secondary` | `#475569` | Descriptions, labels, secondary body copy |
| **Muted Text** | `--cm-text-muted` | `#64748B` | Captions, timestamps, axis labels, placeholder hints |

> **Note on Semantic Status & Data-Source Badges:** Blueprint status hues (`#10B981` Success, `#F59E0B` Warning) and error/info states must be paired with dark foreground text or darkened text shades on tinted `#F8FAFC` / `#F1F5F9` pills so badge text strictly satisfies WCAG 2.1 AA (`4.5:1`). Exact darkened status-text hexes, error hex, and elevation shadow values will be finalized during Phase 2 component token specification (`UD-07`).

---

## 4. Typography (`DD-001`, `BP-S15`)

| Usage | Font Family | Rules |
| :--- | :--- | :--- |
| **Headings & UI Chrome** | `Geist` | Clean hierarchy for page titles, section headers, navigation, buttons, and labels |
| **Body & Tabular Analytics** | `Inter` | High-legibility body copy, tables, tooltips, and metric breakdowns |
| **KPI & Metric Numerals** | `Inter` (`font-variant-numeric: tabular-nums`) | Mandatory tabular numerals on all KPI cards, analytics tables, and comparison columns |

---

## 5. UI Components, States & Data Provenance

1. **Component Library (`BP-S12`, `BP-S15`):** Built on `Tailwind CSS` + `shadcn/ui` + `Lucide` icons + `Recharts` (lazy-loaded).
2. **Card & Surface Treatment:** White cards (`#FFFFFF`) on `#FFFFFF` or `#F8FAFC` surfaces with `1px solid #E2E8F0` borders and subtle light-mode elevation shadows.
3. **Mandatory UI States (`BP-S15`, `BP-S20 #9`):** Every page and data widget must implement:
   - **Loading state** (accessible skeletons/spinners)
   - **Empty state** (clear explanation + next action CTA, e.g., upload CSV/JSON or connect Instagram)
   - **Error state** (actionable retry/status message without leaking internal traces)
4. **Provenance & Demo Distinction (`BP-S4 Mod 1`, `BP-S6`, `BP-S14`):**
   - `synthetic_demo`, `user_upload`, `public_dataset`, `paid_provider`, and live `meta_api` data must display clear, non-ambiguous source badges so creators never mistake demo or public metrics for private connected Insights.

---

## 6. Responsive Layout & Breakpoints (`BP-S16`)

Layouts must use fluid grids/flex containers (`320px` to `1920px+`) with **zero fixed-width layouts** and **zero horizontal overflow**.

| Breakpoint | Target Device Class | Layout Expectations |
| :--- | :--- | :--- |
| `320px` | Small mobile | Single-column stack, compact navigation drawer, stacked KPI cards |
| `375px` | Standard mobile | Single-column stack, readable charts/scrollable tables |
| `768px` | Tablet | 2-column KPI/card grids, collapsible sidebar navigation |
| `1024px` | Small laptop / landscape tablet | Persistent or compact sidebar + multi-column analytics grid |
| `1440px` | Desktop | Full sidebar + primary analytics workspace grid |
| `1920px` | Wide desktop | Constrained readable max-width container so analytics remain scannable |

---

## 7. Accessibility & Keyboard Navigation (`DD-001`)

- **Contrast Target:** Minimum **WCAG 2.1 AA** (`>= 4.5:1` for normal text, `>= 3:1` for large text, icons, and interactive borders/focus indicators).
- **Keyboard Operability:**
  - Full `Tab` / `Shift+Tab` traversal across navigation, filters, tabs, modals, and forms.
  - Skip-to-main-content link at top of page.
  - Clear `:focus-visible` focus rings (high contrast against `#FFFFFF` / `#F8FAFC`, e.g., `#405DE6` or `#0F172A` outer ring).
  - Accessible ARIA labels/roles for icon-only buttons, charts, status badges, and dynamic loading/error regions.

---

## 8. Cross-References

- Design Decision Record: [`DECISIONS.md`](../03-architecture/DECISIONS.md)
- Product Requirements (`NFR-UX-01`, `NFR-RESP-01`): [`PRD.md`](../01-product/PRD.md)
- User Flows: [`USER_FLOWS.md`](./USER_FLOWS.md)
- Acceptance Criteria (`AC-UX-*`): [`ACCEPTANCE_CRITERIA.md`](../01-product/ACCEPTANCE_CRITERIA.md)
