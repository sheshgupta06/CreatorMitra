"""Deterministic, evidence-backed Recommendation Engine across all 8 growth categories."""

from dataclasses import dataclass

from app.modules.growth_strategy.engine.context_builder import StrategyAnalysisContext
from app.modules.growth_strategy.schemas import (
    ConfidenceLevel,
    EffortLevel,
    ImpactLevel,
    PriorityLevel,
    RecommendationCategory,
    RecommendationEvidenceItem,
)

_IMPACT_WEIGHTS: dict[ImpactLevel, float] = {"high": 3.0, "medium": 2.0, "low": 1.0}
_EFFORT_WEIGHTS: dict[EffortLevel, float] = {"low": 1.0, "medium": 1.4, "high": 2.0}
_CONFIDENCE_WEIGHTS: dict[ConfidenceLevel, float] = {
    "high": 1.0,
    "medium": 0.78,
    "low": 0.55,
    "insufficient": 0.35,
}


@dataclass(frozen=True)
class RecommendationDraft:
    """Normalized internal recommendation before persistence."""

    category: RecommendationCategory
    title: str
    priority: PriorityLevel
    priority_score: float
    impact_level: ImpactLevel
    effort_level: EffortLevel
    confidence_level: ConfidenceLevel
    evidence: list[RecommendationEvidenceItem]
    reasoning: str
    expected_direction: str
    required_action: str
    measurement_method: str


def compute_priority_score(
    *,
    impact_level: ImpactLevel,
    effort_level: EffortLevel,
    confidence_level: ConfidenceLevel,
) -> tuple[float, PriorityLevel]:
    """Deterministically rank recommendations by Impact x EvidenceStrength / Effort."""
    raw = (
        _IMPACT_WEIGHTS[impact_level]
        * _CONFIDENCE_WEIGHTS[confidence_level]
        / _EFFORT_WEIGHTS[effort_level]
    )
    score = round(min(100.0, raw * 33.33), 2)
    if score >= 70.0:
        priority: PriorityLevel = "critical"
    elif score >= 45.0:
        priority = "high"
    elif score >= 28.0:
        priority = "medium"
    else:
        priority = "low"
    return score, priority


def _build_rec(
    *,
    category: RecommendationCategory,
    title: str,
    impact_level: ImpactLevel,
    effort_level: EffortLevel,
    confidence_level: ConfidenceLevel,
    evidence: list[RecommendationEvidenceItem],
    reasoning: str,
    expected_direction: str,
    required_action: str,
    measurement_method: str,
) -> RecommendationDraft:
    score, priority = compute_priority_score(
        impact_level=impact_level,
        effort_level=effort_level,
        confidence_level=confidence_level,
    )
    return RecommendationDraft(
        category=category,
        title=title,
        priority=priority,
        priority_score=score,
        impact_level=impact_level,
        effort_level=effort_level,
        confidence_level=confidence_level,
        evidence=evidence,
        reasoning=reasoning,
        expected_direction=expected_direction,
        required_action=required_action,
        measurement_method=measurement_method,
    )


def build_recommendations(ctx: StrategyAnalysisContext) -> list[RecommendationDraft]:
    """Evaluate all 8 creator intelligence rule categories and return prioritized items."""
    ov = ctx.overview
    eng = ov.engagement
    perf = ov.content_performance
    cats = ov.categories
    pat = ov.posting_patterns
    conf = ov.explainability.confidence_level
    n_total = ov.explainability.sample_size_total

    recs: list[RecommendationDraft] = []

    if ctx.has_insufficient_data:
        recs.append(
            _build_rec(
                category="content_consistency",
                title="Establish a Minimum 5-Post Analytics Baseline",
                impact_level="high",
                effort_level="low",
                confidence_level="insufficient",
                evidence=[
                    RecommendationEvidenceItem(
                        metric_key="sample_size_total",
                        observed_value=str(n_total),
                        source_analyzer="intelligence.overview",
                        note="Need >= 3 measurable posts (>= 5 recommended) for reliable patterns.",
                    )
                ],
                reasoning=(
                    f"Only {n_total} post(s) are available in this dataset, so trend metrics "
                    "cannot yet distinguish reliable content signals from noise."
                ),
                expected_direction=(
                    "Improves analytics coverage ratio and unlocks reliable format comparisons."
                ),
                required_action=(
                    "Publish or import at least 3-5 recent posts/Reels with likes, comments, "
                    "views, and UTC timestamps preserved."
                ),
                measurement_method=(
                    "Track sample_size_total >= 5 and data_coverage_pct >= 60% in Creator Score."
                ),
            )
        )

    # 1. Reel optimization
    reels = eng.reels
    posts = eng.posts
    if reels.item_count == 0:
        recs.append(
            _build_rec(
                category="reel_optimization",
                title="Test Short-Form Reels Alongside Existing Feed Posts",
                impact_level="high",
                effort_level="medium",
                confidence_level=conf,
                evidence=[
                    RecommendationEvidenceItem(
                        metric_key="reels_count",
                        observed_value="0 Reels out of " + str(n_total),
                        source_analyzer="intelligence.engagement",
                    )
                ],
                reasoning=(
                    "Your current dataset contains zero Reels, limiting format-level discovery "
                    "evaluation across short-form video vs static posts."
                ),
                expected_direction="Expands reach surface and tests short-form discovery.",
                required_action=(
                    "Publish 1 concise 25-40s educational or narrative Reel per week using a clear "
                    "3-second opening hook."
                ),
                measurement_method=(
                    "Compare Reels avg_views and engagement rate against Feed posts."
                ),
            )
        )
    elif (
        reels.avg_views is not None
        and posts.avg_views is not None
        and reels.avg_views > posts.avg_views
    ):
        ratio = round(reels.avg_views / max(1.0, posts.avg_views), 2)
        recs.append(
            _build_rec(
                category="reel_optimization",
                title="Prioritize High-Retention Reels in Weekly Format Mix",
                impact_level="high",
                effort_level="medium",
                confidence_level=conf,
                evidence=[
                    RecommendationEvidenceItem(
                        metric_key="reels_vs_posts_avg_views",
                        observed_value=(
                            f"Reels {reels.avg_views:.0f} vs Posts {posts.avg_views:.0f} ({ratio}x)"
                        ),
                        source_analyzer="intelligence.engagement",
                    )
                ],
                reasoning=(
                    f"Reels average {ratio}x more views than Feed posts, indicating "
                    "stronger top-of-funnel distribution on short-form video."
                ),
                expected_direction="Supports higher average reach and view discovery per week.",
                required_action=(
                    "Replicate the hook structure of your top Reel across 2 weekly Reels "
                    "targeting 25-45s runtime."
                ),
                measurement_method=(
                    "Monitor Reels avg_views and median performance_index over the next 4 Reels."
                ),
            )
        )

    # 2. Engagement improvement
    avg_er = eng.overall.avg_engagement_rate_by_followers
    if avg_er is not None and avg_er < 0.04:
        recs.append(
            _build_rec(
                category="engagement_improvement",
                title="Strengthen Comment & Save Prompts Inside High-Reach Content",
                impact_level="high",
                effort_level="low",
                confidence_level=conf,
                evidence=[
                    RecommendationEvidenceItem(
                        metric_key="avg_engagement_rate_by_followers",
                        observed_value=f"{avg_er * 100:.2f}%",
                        source_analyzer="intelligence.engagement",
                    )
                ],
                reasoning=(
                    f"Average follower engagement rate is {avg_er * 100:.2f}%, leaving room to "
                    "convert passive views into comments and saves."
                ),
                expected_direction="Gradual lift in comment-to-view and save-to-reach ratios.",
                required_action=(
                    "End every caption with a concrete discussion prompt and build 1 saveable "
                    "checklist frame in Carousels/Reels."
                ),
                measurement_method=(
                    "Measure avg_comments and avg_saves in GET /api/v1/intelligence/engagement."
                ),
            )
        )
    elif (
        eng.overall.avg_saves is not None
        and eng.overall.avg_likes is not None
        and eng.overall.avg_likes > 0
    ):
        save_to_like = round(eng.overall.avg_saves / eng.overall.avg_likes, 2)
        recs.append(
            _build_rec(
                category="engagement_improvement",
                title="Double Down on Reference-Worthy Saveable Formats",
                impact_level="high" if save_to_like < 0.25 else "medium",
                effort_level="low",
                confidence_level=conf,
                evidence=[
                    RecommendationEvidenceItem(
                        metric_key="avg_saves_vs_likes_ratio",
                        observed_value=(
                            f"{eng.overall.avg_saves:.1f} saves / "
                            f"{eng.overall.avg_likes:.1f} likes ({save_to_like}x)"
                        ),
                        source_analyzer="intelligence.engagement",
                    )
                ],
                reasoning=(
                    "Saves reflect high repeat utility. Expanding structured workflows "
                    "reinforces durable engagement signals."
                ),
                expected_direction="Sustains or lifts save_rate and engagement_rate_by_reach.",
                required_action=(
                    "Include a clear 'Save for your next workflow' cue on step-by-step tutorials."
                ),
                measurement_method="Track avg_saves and save_rate per post across 30 days.",
            )
        )

    # 3. Content quality (underperforming review)
    if perf.underperforming_content:
        bottom = perf.underperforming_content[0]
        recs.append(
            _build_rec(
                category="content_quality",
                title="Audit & Re-Frame Underperforming Formats Before Repeating",
                impact_level="medium",
                effort_level="low",
                confidence_level=conf,
                evidence=[
                    RecommendationEvidenceItem(
                        metric_key="underperforming_count",
                        observed_value=(
                            f"{perf.distribution.underperforming_count} item(s); lowest index "
                            f"{bottom.performance_index} ({bottom.media_type})"
                        ),
                        source_analyzer="intelligence.content_performance",
                    )
                ],
                reasoning=(
                    f"{perf.distribution.underperforming_count} item(s) scored in the bottom "
                    f"quartile (median index {perf.distribution.median_score}), suggesting weaker "
                    "hooks or format mismatch."
                ),
                expected_direction=(
                    "Raises median content performance index and reduces low-score outliers."
                ),
                required_action=(
                    f"Before publishing another {bottom.media_type}, pair it with a "
                    "problem-first headline rather than a generic status update."
                ),
                measurement_method=(
                    "Compare bottom-quartile share against performance_distribution.p25_score."
                ),
            )
        )

    # 4. Content consistency & posting strategy
    if pat.cadence_consistency_score is None or pat.cadence_consistency_score < 0.65:
        obs_cadence = (
            f"posts/week={pat.posts_per_week}, consistency={pat.cadence_consistency_score}"
        )
        recs.append(
            _build_rec(
                category="content_consistency",
                title="Adopt a Sustainable 2-3 Posts/Week Publishing Rhythm",
                impact_level="high",
                effort_level="medium",
                confidence_level=conf,
                evidence=[
                    RecommendationEvidenceItem(
                        metric_key="cadence_consistency_score",
                        observed_value=obs_cadence,
                        source_analyzer="intelligence.posting_patterns",
                    )
                ],
                reasoning=(
                    "Consistent spacing reduces multi-day visibility gaps without risking creator "
                    "burnout from daily posting schedules."
                ),
                expected_direction="Improves cadence_consistency_score toward >= 0.70.",
                required_action=(
                    "Lock in 2-3 fixed weekly publishing days (e.g., Mon/Thu or Tue/Fri/Sun) and "
                    "batch-draft scripts 48 hours ahead."
                ),
                measurement_method=(
                    "Monitor cadence_consistency_score and max_gap_days in /posting-patterns."
                ),
            )
        )

    # 5. Posting strategy (respect strict window guard!)
    if pat.recommendation_eligible and pat.recommended_posting_window is not None:
        win = pat.recommended_posting_window
        recs.append(
            _build_rec(
                category="posting_strategy",
                title=(
                    f"Prioritize Observed High-Response Window "
                    f"({win.day_name} {win.utc_hour_bucket})"
                ),
                impact_level="medium",
                effort_level="low",
                confidence_level=conf,
                evidence=[
                    RecommendationEvidenceItem(
                        metric_key="recommended_posting_window",
                        observed_value=(
                            f"{win.day_name} {win.utc_hour_bucket} "
                            f"(n={win.supporting_posts} supporting posts)"
                        ),
                        source_analyzer="intelligence.posting_patterns",
                    )
                ],
                reasoning=(
                    f"Across {pat.total_posts_analyzed} timestamped posts, {win.day_name} during "
                    f"{win.utc_hour_bucket} showed the strongest average engagement signal."
                ),
                expected_direction="Improves early first-hour interaction velocity.",
                required_action=(
                    f"Schedule educational Reels inside {win.day_name} {win.utc_hour_bucket}."
                ),
                measurement_method="Track early-window performance across 4 consecutive weeks.",
            )
        )
    else:
        recs.append(
            _build_rec(
                category="posting_strategy",
                title="Collect Full Timestamped History Before Locking Posting Hours",
                impact_level="low",
                effort_level="low",
                confidence_level=conf,
                evidence=[
                    RecommendationEvidenceItem(
                        metric_key="recommendation_eligible",
                        observed_value=(
                            f"eligible={pat.recommendation_eligible}, "
                            f"n={pat.total_posts_analyzed}"
                        ),
                        source_analyzer="intelligence.posting_patterns",
                        note=pat.recommendation_blocked_reason,
                    )
                ],
                reasoning=(
                    pat.recommendation_blocked_reason
                    or "Posting windows are withheld until >= 10 timestamped posts exist."
                ),
                expected_direction="Unlocks reliable day-and-hour window evidence.",
                required_action=(
                    "Keep exact UTC publication timestamps intact across the next 10 posts across "
                    "multiple days."
                ),
                measurement_method=(
                    "Check recommendation_eligible == true in /intelligence/posting-patterns."
                ),
            )
        )

    # 6. Niche clarity
    if cats.niche_consistency_score is not None and cats.dominant_categories:
        top_cat = cats.dominant_categories[0]
        is_fragmented = cats.niche_consistency_score < 0.50
        recs.append(
            _build_rec(
                category="niche_clarity",
                title=(
                    "Tighten Core Content Pillars Around Primary Performing Niche"
                    if is_fragmented
                    else f"Anchor Series Content Around Top Niche ({top_cat.category_name})"
                ),
                impact_level="high" if is_fragmented else "medium",
                effort_level="low",
                confidence_level=conf,
                evidence=[
                    RecommendationEvidenceItem(
                        metric_key="niche_consistency_score",
                        observed_value=(
                            f"{cats.niche_consistency_score} (top={top_cat.category_name}, "
                            f"share={top_cat.share_ratio * 100:.0f}%)"
                        ),
                        source_analyzer="intelligence.content_categories",
                    )
                ],
                reasoning=(
                    "Clear category positioning helps returning viewers immediately understand why "
                    "to follow and binge related series."
                ),
                expected_direction="Improves repeat-viewer relevance and follower conversion.",
                required_action=(
                    f"Dedicate at least 60% of monthly pieces to '{top_cat.category_name}' "
                    "with recurring series titles."
                ),
                measurement_method="Track niche_consistency_score and category avg_engagement.",
            )
        )

    # 7. Content diversification
    if len(perf.format_performance) <= 1 and n_total >= 2:
        recs.append(
            _build_rec(
                category="content_diversification",
                title="Add Carousel Breakdowns to Complement Single-Format Publishing",
                impact_level="medium",
                effort_level="medium",
                confidence_level=conf,
                evidence=[
                    RecommendationEvidenceItem(
                        metric_key="format_count",
                        observed_value=str(len(perf.format_performance)),
                        source_analyzer="intelligence.content_performance",
                    )
                ],
                reasoning=(
                    "Relying on a single media format leaves save-heavy Carousel learning formats "
                    "untested."
                ),
                expected_direction="Balances fast Reel reach with high-save educational Carousels.",
                required_action=(
                    "Repurpose your top-performing Reel insight into 1 structured Carousel."
                ),
                measurement_method="Compare format averages across REELS and CAROUSEL_ALBUM.",
            )
        )

    # 8. Audience engagement (respect unavailable / missing Insights!)
    available_aud = [a for a in ctx.audience_insights if a.availability_status == "available"]
    if not available_aud:
        aud_note = (
            ctx.audience_insights[0].availability_status
            if ctx.audience_insights
            else "no_audience_insights_synced"
        )
        recs.append(
            _build_rec(
                category="audience_engagement",
                title="Build Qualitative Audience Loops While Demographics Are Unavailable",
                impact_level="medium",
                effort_level="low",
                confidence_level=conf,
                evidence=[
                    RecommendationEvidenceItem(
                        metric_key="audience_insights_availability",
                        observed_value=aud_note,
                        source_analyzer="audience.insights",
                    )
                ],
                reasoning=(
                    "Verified audience demographic breakdowns are currently unavailable or missing "
                    "insights permissions; direct comment polls fill the signal gap ethically."
                ),
                expected_direction="Clarifies viewer skill level and topic demand from comments.",
                required_action=(
                    "Pin one binary question comment on your next 2 posts asking viewers which "
                    "sub-topic they want covered next."
                ),
                measurement_method="Review comment reply depth and question themes weekly.",
            )
        )
    else:
        recs.append(
            _build_rec(
                category="audience_engagement",
                title="Tailor Examples & Depth to Verified Audience Segments",
                impact_level="medium",
                effort_level="low",
                confidence_level="high",
                evidence=[
                    RecommendationEvidenceItem(
                        metric_key="audience_insights_available",
                        observed_value=f"{len(available_aud)} verified breakdown(s)",
                        source_analyzer="audience.insights",
                    )
                ],
                reasoning=(
                    "Available audience breakdowns confirm your active follower profile and can "
                    "guide framing, examples, and language specificity."
                ),
                expected_direction="Increases comment reply rate among core followers.",
                required_action=(
                    "Reference dominant audience context explicitly in the first two slides/lines."
                ),
                measurement_method=(
                    "Track engagement_trend and comment depth across segmented posts."
                ),
            )
        )

    # Deduplicate by (category, title) & sort strictly descending by priority_score
    seen_keys: set[tuple[str, str]] = set()
    unique: list[RecommendationDraft] = []
    for rec in recs:
        key = (rec.category, rec.title)
        if key not in seen_keys:
            seen_keys.add(key)
            unique.append(rec)
    unique.sort(key=lambda r: (-r.priority_score, r.category, r.title))
    return unique
