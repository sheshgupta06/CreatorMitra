# CreatorMitra — Creator Intelligence Engine Formulas & Assumptions (Milestone 4)

- **Reference Code:** [analyzers/common.py](../../backend/app/modules/intelligence/analyzers/common.py), [engagement.py](../../backend/app/modules/intelligence/analyzers/engagement.py), [content_performance.py](../../backend/app/modules/intelligence/analyzers/content_performance.py), [growth.py](../../backend/app/modules/intelligence/analyzers/growth.py), [categories.py](../../backend/app/modules/intelligence/analyzers/categories.py), [posting_patterns.py](../../backend/app/modules/intelligence/analyzers/posting_patterns.py), [creator_score.py](../../backend/app/modules/intelligence/analyzers/creator_score.py)

---

## 1. Missing-Data & Safe Aggregation Rules

For any metric vector $X = [x_1, \dots, x_n]$ where entries may be `NULL`:

$$
X_{\text{valid}} = \{x_i \in X \mid x_i \neq \text{NULL}\}
\qquad
\text{safe\_mean}(X) =
\begin{cases}
\dfrac{1}{|X_{\text{valid}}|}\sum_{x \in X_{\text{valid}}} x & \text{if } |X_{\text{valid}}| > 0 \\
\text{NULL} & \text{if } |X_{\text{valid}}| = 0
\end{cases}
$$

- Unavailable fields are **never** converted to `0` prior to aggregation.
- Zero denominators (`followers_count = 0` or `reach = 0`) yield `NULL` and append a limitation entry.

---

## 2. Component A — Engagement Analyzer

- **Follower Engagement Rate (per item):**
  $$\text{ER}_{\text{followers}}(i) = \frac{\text{likes}_i + \text{comments}_i}{\text{followers\_count}} \quad (\text{NULL unless } \text{followers\_count} > 0, \text{likes}_i \neq \text{NULL}, \text{comments}_i \neq \text{NULL})$$
- **Reach Engagement Rate (per item, non-`public_research` only):**
  $$\text{ER}_{\text{reach}}(i) = \frac{\text{total\_interactions}_i \text{ or } \sum \text{non-null}(\text{likes}_i,\text{comments}_i,\text{shares}_i,\text{saves}_i)}{\text{reach}_i} \quad (\text{NULL if } \text{reach}_i \le 0 \text{ or public\_research})$$
- **Format Segmentation:** Aggregates computed independently for All Media, Posts (`media_product_type != 'REELS'`), and Reels (`media_product_type == 'REELS'`).
- **Engagement Consistency ($n \ge 3$, positive mean $\mu > 0$):**
  $$\text{Consistency} = \frac{1}{1 + \sigma_{\text{pop}}(R) / \mu(R)} \in (0, 1]$$
  Basis priority: `engagement_rate_by_followers` -> `engagement_rate_by_reach` -> `likes_volume_fallback`. Returns `NULL` for $n < 3$.

---

## 3. Component B — Content Performance Analyzer

- **Observable Raw Score:** Built per item exclusively from available signals (`ER_reach` scaled to `0.12`, `ER_followers` scaled to `0.10`, and weighted observable interactions `likes + 2*comments + 2*shares + 3*saves + 0.05*views`, excluding `shares`/`saves`/`reach` for `public_research`). Items with zero non-null signals receive `performance_index = NULL` (`tier = "unmeasurable"`).
- **Dataset-Relative Index ($[0, 100]$):**
  $$\text{PerformanceIndex}(i) = 100 \times \frac{\text{Raw}(i)}{\max_j \text{Raw}(j)}$$
- **Tier Rules ($n_{\text{measurable}} \ge 3$):** `top` if $\ge P_{75}$; `underperforming` if $\le P_{25}$ and $< P_{50}$; otherwise `average`.

---

## 4. Component C — Creator Growth Analyzer

- **Historical Follower Delta ($n_{\text{follower\_snaps}} \ge 2$):**
  $$\Delta_{\text{followers}} = F_{\text{latest}} - F_{\text{start}}, \qquad \text{GrowthRate\%} = \frac{\Delta_{\text{followers}}}{F_{\text{start}}} \times 100, \qquad \text{DailyAvg} = \frac{\Delta_{\text{followers}}}{\max(1, \Delta\text{days})}$$
  If $< 2$ historical follower snapshots exist, all follower growth fields return `NULL` (no synthetic backfilling).
- **Cadence & Engagement Trends ($n \ge 4$ chronological items):** Second chronological half average compared to first half (`> +5%` = `increasing`/`improving`, `< -5%` = `decreasing`/`declining`, within `±5%` = `stable`).
- **Growth Consistency:** Share of non-negative follower snapshot transitions ($n \ge 3$), or non-declining chronological performance transitions ($n \ge 4$).

---

## 5. Component D — Content Category Intelligence

- **Deterministic Classification:** Tokenized caption words and hashtags are matched against `CATEGORY_RULES` (`tech`, `education`, `fitness`, `fashion`, `beauty`, `food`, `travel`, `finance`, `entertainment`, `lifestyle`), falling back to assigned `CreatorCategory` / `detected_category` or `uncategorized`.
- **Niche Consistency & Concentration (across categorized items):**
  $$\text{NicheConsistency} = \max_k \left(\frac{c_k}{N_{\text{cat}}}\right), \qquad \text{Herfindahl} = \sum_k \left(\frac{c_k}{N_{\text{cat}}}\right)^2$$

---

## 6. Component E — Posting Pattern Analyzer

- **Posts Per Week ($n \ge 2$):** $\dfrac{n}{\max(1, \text{span\_days})} \times 7$
- **Cadence Consistency ($n \ge 3$):** $1 / (1 + \sigma(\text{gaps}) / \mu(\text{gaps}))$ over consecutive UTC inter-post gaps.
- **Best Posting Window Guard:** `recommended_posting_window` is emitted **only** when `n >= 10`, timestamps are not date-only (`00:00:00 UTC`), and at least `2` `(day, 4h_utc_bucket)` windows contain `>= 2` measurable posts each. Otherwise `recommendation_eligible = false` and `recommended_posting_window = NULL`.

---

## 7. Component F — Creator Intelligence Score ($0\text{–}100$ Heuristic)

Base weights:
- `engagement_quality`: **0.30** — $\min(100, (\overline{\text{ER}}_{\text{followers}} / 0.08) \times 100)$ or reach-rate fallback (`0.10` ceiling)
- `content_performance`: **0.25** — $0.6 \cdot P_{50}(\text{Index}) + 0.4 \cdot P_{75}(\text{Index})$
- `consistency`: **0.20** — mean of available `engagement_consistency` and `cadence_consistency` $\times 100$
- `growth_trend`: **0.15** — $50 + \text{clamp}(\text{delta}, -50, +50)$ from available follower/engagement trends
- `content_diversity_focus`: **0.10** — $0.6 \cdot (\text{NicheConsistency} \times 100) + 0.4 \cdot \min(100, \text{formats} \times 35)$

**Weight Renormalization & Coverage Gate:**

$$
W_{\text{active}} = \sum_{d \in \text{available}} w_d, \qquad w_d^{\text{eff}} = \frac{w_d}{W_{\text{active}}}
$$

- If $n < 3$, active dimensions $< 2$, or $W_{\text{active}} < 0.40$: returns `overall_score = NULL`, `insufficient_data = true`, `score_band = "insufficient_data"`.
- Always includes `official_metric_disclaimer` clarifying it is a heuristic CreatorMitra metric, not an official Instagram score.
