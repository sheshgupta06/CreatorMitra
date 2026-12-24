"""Component F: Explainable Creator Intelligence Score (0-100 heuristic model)."""

from app.modules.intelligence.analyzers.common import (
    MediaAnalysisInput,
    ProfileAnalysisInput,
    build_explainability,
)
from app.modules.intelligence.schemas import (
    ContentCategoriesResponse,
    ContentPerformanceResponse,
    CreatorScoreResponse,
    EngagementAnalysisResponse,
    GrowthAnalysisResponse,
    PostingPatternsResponse,
    ScoreDimensionDetail,
)
from app.schemas.common import ProvenanceMetadata

DIMENSION_WEIGHTS: dict[str, float] = {
    "engagement_quality": 0.30,
    "content_performance": 0.25,
    "consistency": 0.20,
    "growth_trend": 0.15,
    "content_diversity_focus": 0.10,
}

OFFICIAL_DISCLAIMER = (
    "Heuristic CreatorMitra intelligence score derived from available creator metrics; "
    "never an official Instagram platform score."
)


def _clamp_100(val: float) -> float:
    return round(max(0.0, min(100.0, val)), 2)


def analyze_creator_score(
    profile: ProfileAnalysisInput,
    media: list[MediaAnalysisInput],
    *,
    engagement: EngagementAnalysisResponse,
    performance: ContentPerformanceResponse,
    growth: GrowthAnalysisResponse,
    categories: ContentCategoriesResponse,
    posting_patterns: PostingPatternsResponse,
    provenance: ProvenanceMetadata,
) -> CreatorScoreResponse:
    """Compute a weighted, coverage-aware 0-100 score returning None if data is insufficient."""
    is_public = profile.source_type == "public_research"

    # 1. Engagement quality (0.30)
    eng_subscore: float | None = None
    eng_rationale = "Insufficient engagement metrics (no follower/reach denominator available)."
    if engagement.overall.avg_engagement_rate_by_followers is not None:
        er = engagement.overall.avg_engagement_rate_by_followers
        eng_subscore = _clamp_100((er / 0.08) * 100.0)
        eng_rationale = (
            f"Scaled mean follower engagement rate {er:.4f} against 0.08 reference ceiling."
        )
    elif engagement.overall.avg_engagement_rate_by_reach is not None:
        err = engagement.overall.avg_engagement_rate_by_reach
        eng_subscore = _clamp_100((err / 0.10) * 100.0)
        eng_rationale = (
            f"Scaled mean reach engagement rate {err:.4f} against 0.10 reference ceiling."
        )

    # 2. Content performance (0.25)
    perf_subscore: float | None = None
    perf_rationale = "Insufficient measurable media performance data."
    if (
        performance.distribution.measurable_count >= 2
        and performance.distribution.median_score is not None
    ):
        # Higher median relative to creator top post shows consistent strong hits vs one-off fluke
        median_s = performance.distribution.median_score
        p75_s = performance.distribution.p75_score or median_s
        perf_subscore = _clamp_100(0.6 * median_s + 0.4 * p75_s)
        perf_rationale = (
            f"Combined median index ({median_s:.1f}) and upper-quartile index ({p75_s:.1f}) "
            f"across {performance.distribution.measurable_count} measurable posts."
        )

    # 3. Consistency (0.20)
    cons_parts = [
        v * 100.0
        for v in (
            engagement.engagement_consistency_score,
            posting_patterns.cadence_consistency_score,
        )
        if v is not None
    ]
    cons_subscore: float | None = None
    cons_rationale = "Requires at least 3 posts to measure engagement or cadence consistency."
    if cons_parts:
        cons_subscore = _clamp_100(sum(cons_parts) / len(cons_parts))
        cons_rationale = (
            f"Averaged {len(cons_parts)} available consistency signal(s) "
            "(cadence and/or engagement stability)."
        )

    # 4. Growth trend (0.15)
    growth_parts: list[float] = []
    if growth.follower_growth_rate_pct is not None:
        growth_parts.append(
            _clamp_100(50.0 + max(-50.0, min(50.0, growth.follower_growth_rate_pct * 2.0)))
        )
    if growth.engagement_change_pct is not None:
        growth_parts.append(_clamp_100(50.0 + max(-50.0, min(50.0, growth.engagement_change_pct))))
    elif growth.performance_change_pct is not None:
        growth_parts.append(_clamp_100(50.0 + max(-50.0, min(50.0, growth.performance_change_pct))))

    growth_subscore: float | None = None
    growth_rationale = "Insufficient chronological history (>= 2 follower snapshots or >= 4 posts)."
    if growth_parts:
        growth_subscore = _clamp_100(sum(growth_parts) / len(growth_parts))
        growth_rationale = (
            f"Evaluated {len(growth_parts)} chronological trend signal(s) "
            "centered at 50 neutral baseline."
        )

    # 5. Content diversity & niche focus (0.10)
    div_subscore: float | None = None
    div_rationale = "No categorized posts or format diversity available."
    if len(media) >= 2:
        format_count = len(performance.format_performance)
        format_score = min(100.0, format_count * 35.0)
        niche_score = (
            categories.niche_consistency_score * 100.0
            if categories.niche_consistency_score is not None
            else 50.0
        )
        div_subscore = _clamp_100(0.6 * niche_score + 0.4 * format_score)
        div_rationale = (
            f"Balanced niche focus ({niche_score:.1f}) and active format variety "
            f"({format_count} format(s))."
        )

    raw_dims = [
        (
            "engagement_quality",
            "Engagement Quality",
            DIMENSION_WEIGHTS["engagement_quality"],
            eng_subscore,
            "min(100, (avg_er_followers / 0.08) * 100) or reach-rate fallback",
            eng_rationale,
        ),
        (
            "content_performance",
            "Content Performance Stability",
            DIMENSION_WEIGHTS["content_performance"],
            perf_subscore,
            "0.6 * median_index + 0.4 * p75_index across measurable media",
            perf_rationale,
        ),
        (
            "consistency",
            "Posting & Engagement Consistency",
            DIMENSION_WEIGHTS["consistency"],
            cons_subscore,
            "mean(engagement_consistency, cadence_consistency) * 100",
            cons_rationale,
        ),
        (
            "growth_trend",
            "Growth & Momentum Trend",
            DIMENSION_WEIGHTS["growth_trend"],
            growth_subscore,
            "50 + clamped chronological follower & engagement delta",
            growth_rationale,
        ),
        (
            "content_diversity_focus",
            "Niche Focus & Format Balance",
            DIMENSION_WEIGHTS["content_diversity_focus"],
            div_subscore,
            "0.6 * (niche_consistency * 100) + 0.4 * min(100, formats * 35)",
            div_rationale,
        ),
    ]

    active_weight = sum(w for _, _, w, sub, _, _ in raw_dims if sub is not None)
    available_count = sum(1 for _, _, _, sub, _, _ in raw_dims if sub is not None)

    dimensions: list[ScoreDimensionDetail] = []
    for key, label, cfg_w, sub, formula, rationale in raw_dims:
        eff_w = round(cfg_w / active_weight, 4) if (sub is not None and active_weight > 0) else 0.0
        dimensions.append(
            ScoreDimensionDetail(
                dimension_key=key,
                label=label,
                configured_weight=cfg_w,
                effective_weight=eff_w,
                available=sub is not None,
                subscore=sub,
                formula=formula,
                rationale=rationale,
            )
        )

    coverage_pct = round(active_weight * 100.0, 2)
    insufficient = len(media) < 3 or available_count < 2 or active_weight < 0.40

    overall_score: float | None = None
    score_band = "insufficient_data"
    if not insufficient:
        overall_score = round(
            sum(d.subscore * d.effective_weight for d in dimensions if d.subscore is not None),
            2,
        )
        if overall_score >= 80.0:
            score_band = "excellent"
        elif overall_score >= 60.0:
            score_band = "strong"
        elif overall_score >= 40.0:
            score_band = "developing"
        else:
            score_band = "early"

    extra_limitations: list[str] = [OFFICIAL_DISCLAIMER]
    if insufficient:
        extra_limitations.append(
            f"Overall score withheld (insufficient data: n={len(media)}, "
            f"active_dimensions={available_count}, coverage={coverage_pct}%)."
        )

    explainability = build_explainability(
        media=media,
        sample_size_evaluated=len(media),
        include_private_insights=not is_public,
        followers_count=profile.followers_count,
        coverage_override=active_weight,
        calculation_methods={
            "weighted_score": (
                "Renormalized sum of available subscores when n >= 3 & coverage >= 40%"
            ),
            "weights": (
                "engagement_quality=0.30, content_performance=0.25, consistency=0.20, "
                "growth=0.15, diversity=0.10"
            ),
        },
        extra_limitations=extra_limitations,
    )

    return CreatorScoreResponse(
        creator_profile_id=profile.id,
        overall_score=overall_score,
        score_band=score_band,  # type: ignore[arg-type]
        insufficient_data=insufficient,
        official_metric_disclaimer=OFFICIAL_DISCLAIMER,
        data_coverage_pct=coverage_pct,
        dimensions=dimensions,
        provenance=provenance,
        explainability=explainability,
    )
