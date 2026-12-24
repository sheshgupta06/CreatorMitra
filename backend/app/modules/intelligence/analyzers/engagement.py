"""Component A: Engagement Analyzer (follower-based, reach-based, post vs Reel, consistency)."""

from app.modules.intelligence.analyzers.common import (
    MediaAnalysisInput,
    ProfileAnalysisInput,
    build_explainability,
    compute_consistency_score,
    compute_item_follower_engagement,
    compute_item_reach_engagement,
    safe_mean,
)
from app.modules.intelligence.schemas import (
    EngagementAnalysisResponse,
    FormatEngagementStats,
    MediaEngagementItem,
)
from app.schemas.common import ProvenanceMetadata


def _aggregate_stats(
    items: list[MediaAnalysisInput],
    *,
    followers_count: int | None,
    is_public_research: bool,
) -> FormatEngagementStats:
    if not items:
        return FormatEngagementStats(item_count=0, measurable_count=0)

    er_followers: list[float | int | None] = []
    er_reach: list[float | int | None] = []
    measurable = 0
    for item in items:
        ef = compute_item_follower_engagement(item, followers_count)
        er = compute_item_reach_engagement(item, is_public_research=is_public_research)
        er_followers.append(ef)
        er_reach.append(er)
        if item.likes is not None or item.comments is not None or (
            not is_public_research and item.reach is not None
        ):
            measurable += 1

    return FormatEngagementStats(
        item_count=len(items),
        measurable_count=measurable,
        avg_likes=safe_mean([m.likes for m in items]),
        avg_comments=safe_mean([m.comments for m in items]),
        avg_shares=None if is_public_research else safe_mean([m.shares for m in items]),
        avg_saves=None if is_public_research else safe_mean([m.saves for m in items]),
        avg_views=safe_mean([m.views for m in items]),
        avg_reach=None if is_public_research else safe_mean([m.reach for m in items]),
        avg_engagement_rate_by_followers=safe_mean(er_followers),
        avg_engagement_rate_by_reach=safe_mean(er_reach),
    )


def analyze_engagement(
    profile: ProfileAnalysisInput,
    media: list[MediaAnalysisInput],
    *,
    provenance: ProvenanceMetadata,
) -> EngagementAnalysisResponse:
    """Compute explainable engagement statistics while guarding NULL and zero denominators."""
    is_public = profile.source_type == "public_research"
    ordered = sorted(media, key=lambda m: m.published_at, reverse=True)

    reel_items = [m for m in ordered if m.media_product_type == "REELS"]
    post_items = [m for m in ordered if m.media_product_type != "REELS"]

    overall_stats = _aggregate_stats(
        ordered,
        followers_count=profile.followers_count,
        is_public_research=is_public,
    )
    post_stats = _aggregate_stats(
        post_items,
        followers_count=profile.followers_count,
        is_public_research=is_public,
    )
    reel_stats = _aggregate_stats(
        reel_items,
        followers_count=profile.followers_count,
        is_public_research=is_public,
    )

    per_item_rows: list[MediaEngagementItem] = []
    follower_rates: list[float] = []
    reach_rates: list[float] = []
    like_counts: list[float] = []

    for item in ordered:
        ef = compute_item_follower_engagement(item, profile.followers_count)
        er = compute_item_reach_engagement(item, is_public_research=is_public)
        if ef is not None:
            follower_rates.append(ef)
        if er is not None:
            reach_rates.append(er)
        if item.likes is not None:
            like_counts.append(float(item.likes))

        per_item_rows.append(
            MediaEngagementItem(
                media_id=item.id,
                external_media_id=item.external_media_id,
                media_type=item.media_type,
                media_product_type=item.media_product_type,
                published_at=item.published_at,
                likes=item.likes,
                comments=item.comments,
                shares=None if is_public else item.shares,
                saves=None if is_public else item.saves,
                views=item.views,
                reach=None if is_public else item.reach,
                engagement_rate_by_followers=ef,
                engagement_rate_by_reach=er,
            )
        )

    consistency_score: float | None = None
    consistency_basis: str | None = None
    if len(follower_rates) >= 3:
        consistency_score = compute_consistency_score(follower_rates)
        consistency_basis = "engagement_rate_by_followers"
    elif len(reach_rates) >= 3:
        consistency_score = compute_consistency_score(reach_rates)
        consistency_basis = "engagement_rate_by_reach"
    elif len(like_counts) >= 3:
        consistency_score = compute_consistency_score(like_counts)
        consistency_basis = "likes_volume_fallback"

    extra_limitations: list[str] = []
    if consistency_score is None:
        extra_limitations.append(
            "Engagement consistency requires at least 3 measurable items with positive mean."
        )

    explainability = build_explainability(
        media=ordered,
        sample_size_evaluated=overall_stats.measurable_count,
        include_private_insights=not is_public,
        followers_count=profile.followers_count,
        calculation_methods={
            "engagement_rate_by_followers": (
                "(likes + comments) / followers_count (NULL if missing/zero)"
            ),
            "engagement_rate_by_reach": "total_interactions / reach (private/upload/demo only)",
            "engagement_consistency": "1 / (1 + pstdev(rate) / mean(rate)) across >= 3 items",
        },
        extra_limitations=extra_limitations,
    )

    return EngagementAnalysisResponse(
        creator_profile_id=profile.id,
        username=profile.username,
        followers_count=profile.followers_count,
        overall=overall_stats,
        posts=post_stats,
        reels=reel_stats,
        engagement_consistency_score=consistency_score,
        consistency_basis=consistency_basis,
        items=per_item_rows,
        provenance=provenance,
        explainability=explainability,
    )
