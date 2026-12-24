# CreatorMitra — Growth Recommendation & Action Planning Rules

**Implemented In:**  
- [recommendation_engine.py](../../backend/app/modules/growth_strategy/engine/recommendation_engine.py)  
- [action_planner.py](../../backend/app/modules/growth_strategy/engine/action_planner.py)  
- [validation.py](../../backend/app/modules/growth_strategy/engine/validation.py)

## 1. Deterministic Priority Ranking Formula

Every recommendation is scored deterministically regardless of whether an external LLM is enabled:

`priority_score = min(100.0, round((impact_weight * confidence_weight / effort_weight) * 33.33, 2))`

- **Impact weights:** `high = 3.0`, `medium = 2.0`, `low = 1.0`
- **Confidence weights:** `high = 1.0`, `medium = 0.78`, `low = 0.55`, `insufficient = 0.35`
- **Effort weights:** `low = 1.0`, `medium = 1.4`, `high = 2.0`
- **Priority bands:**
  - `critical`: `priority_score >= 70.0`
  - `high`: `priority_score >= 45.0`
  - `medium`: `priority_score >= 28.0`
  - `low`: `priority_score < 28.0`

Final recommendations are deduplicated by `(category, title)` and sorted strictly by `(-priority_score, category, title)`.

## 2. Eight Supported Recommendation Categories

1. `content_consistency`: Triggered on insufficient baseline (`sample_size < 3`) or uneven cadence (`cadence_consistency_score < 0.65` or unavailable). Recommends sustainable 2–3 posts/week cadence rather than daily spam.
2. `reel_optimization`: Triggered either when `reels.item_count == 0` (suggests testing 25–40s Reels) or when `reels.avg_views > posts.avg_views` (suggests replicating top-performing Reel hooks).
3. `engagement_improvement`: Triggered when follower engagement rate `< 4%` (comment/save CTA cues) or evaluates observed `avg_saves / avg_likes` ratio.
4. `content_quality`: Triggered when `underperforming_content` contains bottom-quartile outliers; recommends auditing hook clarity before repeating the underperforming format.
5. `posting_strategy`: Respects Milestone 4's strict `recommendation_eligible` guard (`>= 10` timestamped posts). Only surfaces day/hour windows when `recommendation_eligible=True`; otherwise recommends preserving clean UTC timestamps.
6. `niche_clarity`: Evaluates `niche_consistency_score` and `dominant_categories[0]` (`< 0.50` flags pillar fragmentation; `>= 0.50` anchors recurring series).
7. `content_diversification`: Triggered when `len(format_performance) <= 1` and `sample_size >= 2`, recommending pairing Carousels with short-form video.
8. `audience_engagement`: Checks verified `AudienceInsights` availability (`availability_status == "available"`). When unavailable or blocked (`public_research`), recommends ethical qualitative comment polls instead of guessing demographics.

## 3. Realistic Action Planning & Ethical Guardrails

- **7-Day Plan (`7_day`):** Exactly 7 sequential daily tasks (`day_number` 1–7) mixing analytics audit, scripting, publishing 2 focused pieces (1 Reel + 1 Carousel), comment engagement, and snapshot logging.
- **30-Day Roadmap (`30_day`):** 4 weekly phases (`week_number` 1–4) plus observed baseline `KPIBenchmarkItem` entries (`Average Engagement Rate`, `Reel Average Views`, `Publishing Cadence`, `Median Performance Index`, and `Observed Follower Delta` when history exists).
- **Output Sanitization:** `validation.py` strips virality/follower guarantees (`guarantee`, `viral`, `10k followers`, etc.) from AI-generated copy before persistence or API serialization.
