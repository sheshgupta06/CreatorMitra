"""Component B: Content Performance Analyzer (ranking, formats, distribution, tiers)."""

from collections import defaultdict

from app.modules.intelligence.analyzers.categories import (
    build_category_buckets,
    classify_media_category,
)
from app.modules.intelligence.analyzers.common import (
    MediaAnalysisInput,
    ProfileAnalysisInput,
    build_explainability,
    compute_item_follower_engagement,
    compute_item_reach_engagement,
    paginate_list,
    safe_mean,
    safe_percentile,
)
from app.modules.intelligence.schemas import (
    ContentPerformanceResponse,
    FormatPerformanceSummary,
    PerformanceDistributionSummary,
    RankedMediaPerformanceItem,
)
from app.schemas.common import ProvenanceMetadata, build_pagination_meta


def _compute_raw_observable_score(
    item: MediaAnalysisInput,
    *,
    followers_count: int | None,
    is_public_research: bool,
) -> tuple[float | None, list[str]]:
    """Compute a strictly observable per-item score from non-null metrics only."""
    signals: list[str] = []
    components: list[float] = []

    er_reach = compute_item_reach_engagement(item, is_public_research=is_public_research)
    if er_reach is not None:
        signals.append("engagement_rate_by_reach")
        components.append(min(100.0, (er_reach / 0.12) * 100.0))

    er_followers = compute_item_follower_engagement(item, followers_count)
    if er_followers is not None:
        signals.append("engagement_rate_by_followers")
        components.append(min(100.0, (er_followers / 0.10) * 100.0))

    if item.likes is not None or item.comments is not None or item.views is not None:
        weighted_vol = 0.0
        if item.likes is not None:
            signals.append("likes")
            weighted_vol += float(item.likes)
        if item.comments is not None:
            signals.append("comments")
            weighted_vol += float(item.comments) * 2.0
        if not is_public_research and item.shares is not None:
            signals.append("shares")
            weighted_vol += float(item.shares) * 2.0
        if not is_public_research and item.saves is not None:
            signals.append("saves")
            weighted_vol += float(item.saves) * 3.0
        if item.views is not None:
            signals.append("views")
            weighted_vol += float(item.views) * 0.05
        components.append(weighted_vol)

    if not components:
        return None, []
    return float(components[0]) if len(components) == 1 else sum(components), signals


def _normalize_dataset_scores(
    raw_scores: dict[object, float | None],
) -> dict[object, float | None]:
    """Scale observable raw values relative to creator's own dataset max -> [0, 100]."""
    valid = [v for v in raw_scores.values() if v is not None]
    if not valid:
        return {k: None for k in raw_scores}
    max_val = max(valid)
    if max_val <= 0.0:
        return {k: (0.0 if v is not None else None) for k, v in raw_scores.items()}
    return {
        k: (round((v / max_val) * 100.0, 2) if v is not None else None)
        for k, v in raw_scores.items()
    }


def analyze_content_performance(
    profile: ProfileAnalysisInput,
    media: list[MediaAnalysisInput],
    *,
    provenance: ProvenanceMetadata,
    page: int = 1,
    page_size: int = 10,
) -> ContentPerformanceResponse:
    """Analyze best posts, best Reels, underperforming items, formats, and distribution."""
    is_public = profile.source_type == "public_research"
    raw_map: dict[object, float | None] = {}
    signals_map: dict[object, list[str]] = {}
    for item in media:
        raw_val, sigs = _compute_raw_observable_score(
            item,
            followers_count=profile.followers_count,
            is_public_research=is_public,
        )
        raw_map[item.id] = raw_val
        signals_map[item.id] = sigs

    norm_scores = _normalize_dataset_scores(raw_map)
    measurable_scores = sorted(
        float(v) for v in norm_scores.values() if v is not None
    )
    p25 = safe_percentile(measurable_scores, 0.25)
    median = safe_percentile(measurable_scores, 0.50)
    p75 = safe_percentile(measurable_scores, 0.75)

    ranked_drafts: list[RankedMediaPerformanceItem] = []
    for item in media:
        score = norm_scores.get(item.id)
        if score is None:
            tier = "unmeasurable"
        elif len(measurable_scores) >= 3 and p75 is not None and score >= p75:
            tier = "top"
        elif len(measurable_scores) >= 3 and p25 is not None and score <= p25 and (
            median is not None and score < median
        ):
            tier = "underperforming"
        elif len(measurable_scores) < 3 and max(measurable_scores, default=-1.0) == score:
            tier = "top"
        else:
            tier = "average"

        _, cat_name = classify_media_category(item, profile)
        caption_preview = (
            (item.caption[:97] + "...")
            if item.caption and len(item.caption) > 100
            else item.caption
        )
        ranked_drafts.append(
            RankedMediaPerformanceItem(
                rank=None,
                media_id=item.id,
                external_media_id=item.external_media_id,
                media_type=item.media_type,
                media_product_type=item.media_product_type,
                caption_preview=caption_preview,
                matched_category=cat_name,
                published_at=item.published_at,
                performance_index=score,
                tier=tier,  # type: ignore[arg-type]
                likes=item.likes,
                comments=item.comments,
                views=item.views,
                reach=None if is_public else item.reach,
                saves=None if is_public else item.saves,
                engagement_rate_by_followers=compute_item_follower_engagement(
                    item, profile.followers_count
                ),
                engagement_rate_by_reach=compute_item_reach_engagement(
                    item, is_public_research=is_public
                ),
                signals_used=signals_map[item.id],
            )
        )

    ranked_drafts.sort(
        key=lambda row: (
            row.performance_index is None,
            -(row.performance_index or 0.0),
            -row.published_at.timestamp(),
        )
    )
    ranked_items: list[RankedMediaPerformanceItem] = []
    rank_counter = 1
    for row in ranked_drafts:
        if row.performance_index is not None:
            ranked_items.append(row.model_copy(update={"rank": rank_counter}))
            rank_counter += 1
        else:
            ranked_items.append(row)

    best_posts = [
        r
        for r in ranked_items
        if r.media_product_type != "REELS" and r.performance_index is not None
    ][:5]
    best_reels = [
        r
        for r in ranked_items
        if r.media_product_type == "REELS" and r.performance_index is not None
    ][:5]
    underperforming = [r for r in ranked_items if r.tier == "underperforming"]

    # Format comparison
    by_format: dict[str, list[MediaAnalysisInput]] = defaultdict(list)
    for item in media:
        fmt_key = (
            f"{item.media_type}:{item.media_product_type}"
            if item.media_product_type
            else item.media_type
        )
        by_format[fmt_key].append(item)

    format_summaries: list[FormatPerformanceSummary] = []
    for fmt_key, items in sorted(by_format.items()):
        er_vals = [compute_item_follower_engagement(m, profile.followers_count) for m in items]
        perf_vals = [norm_scores.get(m.id) for m in items]
        format_summaries.append(
            FormatPerformanceSummary(
                format_key=fmt_key,
                item_count=len(items),
                avg_performance_index=safe_mean(perf_vals),
                avg_likes=safe_mean([m.likes for m in items]),
                avg_comments=safe_mean([m.comments for m in items]),
                avg_views=safe_mean([m.views for m in items]),
                avg_engagement_rate_by_followers=safe_mean(er_vals),
            )
        )
    format_summaries.sort(key=lambda f: -(f.avg_performance_index or -1.0))

    top_categories = build_category_buckets(profile, media, performance_scores=norm_scores)

    distribution = PerformanceDistributionSummary(
        measurable_count=len(measurable_scores),
        unmeasurable_count=len(media) - len(measurable_scores),
        min_score=round(measurable_scores[0], 2) if measurable_scores else None,
        p25_score=p25,
        median_score=median,
        p75_score=p75,
        max_score=round(measurable_scores[-1], 2) if measurable_scores else None,
        top_count=sum(1 for r in ranked_items if r.tier == "top"),
        average_count=sum(1 for r in ranked_items if r.tier == "average"),
        underperforming_count=len(underperforming),
    )

    paged_items, total_items = paginate_list(ranked_items, page=page, page_size=page_size)
    extra_limitations: list[str] = []
    if distribution.unmeasurable_count > 0:
        extra_limitations.append(
            f"{distribution.unmeasurable_count} media item(s) had all performance metrics NULL "
            "and were marked 'unmeasurable' instead of zero-ranked."
        )
    if len(measurable_scores) < 3:
        extra_limitations.append(
            "Quartile classification (underperforming threshold) requires >= 3 measurable items."
        )

    explainability = build_explainability(
        media=media,
        sample_size_evaluated=len(measurable_scores),
        include_private_insights=not is_public,
        followers_count=profile.followers_count,
        calculation_methods={
            "performance_index": (
                "Relative 0-100 index scaled within creator dataset using non-null signals"
            ),
            "tier_rules": "Top quartile >= p75; underperforming <= p25 & < median (for n >= 3)",
        },
        extra_limitations=extra_limitations,
    )

    return ContentPerformanceResponse(
        creator_profile_id=profile.id,
        best_posts=best_posts,
        best_reels=best_reels,
        underperforming_content=underperforming,
        top_categories=top_categories,
        format_performance=format_summaries,
        distribution=distribution,
        ranked_items=paged_items,
        pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total_items),
        provenance=provenance,
        explainability=explainability,
    )
