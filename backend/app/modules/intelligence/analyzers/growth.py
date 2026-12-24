"""Component C: Creator Growth Analyzer (historical followers, cadence & engagement trends)."""

from datetime import UTC, datetime

from app.modules.intelligence.analyzers.common import (
    MediaAnalysisInput,
    PerformancePointInput,
    ProfileAnalysisInput,
    build_explainability,
    compute_item_follower_engagement,
    paginate_list,
)
from app.modules.intelligence.schemas import (
    GrowthAnalysisResponse,
    GrowthTrajectoryPoint,
    TrendDirection,
)
from app.schemas.common import ProvenanceMetadata, build_pagination_meta


def _classify_delta(
    first_avg: float, second_avg: float, *, mode: str
) -> tuple[TrendDirection, float | None]:
    if first_avg == 0.0:
        if second_avg > 0.0:
            return ("increasing" if mode == "cadence" else "improving"), None
        return "stable", 0.0
    pct = round(((second_avg - first_avg) / first_avg) * 100.0, 2)
    if pct > 5.0:
        direction: TrendDirection = "increasing" if mode == "cadence" else "improving"
    elif pct < -5.0:
        direction = "decreasing" if mode == "cadence" else "declining"
    else:
        direction = "stable"
    return direction, pct


def analyze_creator_growth(
    profile: ProfileAnalysisInput,
    media: list[MediaAnalysisInput],
    snapshots: list[PerformancePointInput],
    *,
    provenance: ProvenanceMetadata,
    page: int = 1,
    page_size: int = 30,
) -> GrowthAnalysisResponse:
    """Analyze real historical follower deltas, cadence trends, and engagement trends."""
    is_public = profile.source_type == "public_research"
    ordered_snaps = sorted(snapshots, key=lambda s: s.snapshot_date)
    ordered_media = sorted(media, key=lambda m: m.published_at)

    follower_snaps = [s for s in ordered_snaps if s.followers_count is not None]
    follower_available = len(follower_snaps) >= 2

    starting_followers: int | None = None
    latest_followers: int | None = None
    net_change: int | None = None
    growth_rate_pct: float | None = None
    avg_daily_change: float | None = None

    if follower_available:
        first_f = follower_snaps[0].followers_count
        last_f = follower_snaps[-1].followers_count
        assert first_f is not None and last_f is not None
        starting_followers = first_f
        latest_followers = last_f
        net_change = last_f - first_f
        if first_f > 0:
            growth_rate_pct = round((net_change / first_f) * 100.0, 2)
        span_days = max(
            1, (follower_snaps[-1].snapshot_date - follower_snaps[0].snapshot_date).days
        )
        avg_daily_change = round(net_change / span_days, 2)

    # Posting frequency trend from chronological media timestamps
    posts_per_week_overall: float | None = None
    prev_ppw: float | None = None
    recent_ppw: float | None = None
    posting_trend: TrendDirection = "insufficient_data"

    if len(ordered_media) >= 2:
        total_days = max(
            1.0,
            (ordered_media[-1].published_at - ordered_media[0].published_at).total_seconds()
            / 86400.0,
        )
        posts_per_week_overall = round((len(ordered_media) / total_days) * 7.0, 4)

    if len(ordered_media) >= 4:
        midpoint_ts = ordered_media[0].published_at + (
            ordered_media[-1].published_at - ordered_media[0].published_at
        ) / 2
        half_days = max(
            1.0, (ordered_media[-1].published_at - midpoint_ts).total_seconds() / 86400.0
        )
        first_half = [m for m in ordered_media if m.published_at <= midpoint_ts]
        second_half = [m for m in ordered_media if m.published_at > midpoint_ts]
        prev_ppw = round((len(first_half) / half_days) * 7.0, 4)
        recent_ppw = round((len(second_half) / half_days) * 7.0, 4)
        posting_trend, _ = _classify_delta(prev_ppw, recent_ppw, mode="cadence")

    # Engagement & observable performance trend across chronological halves
    engagement_trend: TrendDirection = "insufficient_data"
    engagement_change_pct: float | None = None
    performance_trend: TrendDirection = "insufficient_data"
    performance_change_pct: float | None = None

    er_series: list[float] = []
    perf_series: list[float] = []
    for item in ordered_media:
        er = compute_item_follower_engagement(item, profile.followers_count)
        if er is not None:
            er_series.append(er)
        if item.likes is not None or item.comments is not None or item.views is not None:
            score_val = float(item.likes or 0) + float(item.comments or 0) * 2.0
            if item.views is not None:
                score_val += float(item.views) * 0.05
            perf_series.append(score_val)

    if len(er_series) >= 4:
        mid = len(er_series) // 2
        first_er = sum(er_series[:mid]) / len(er_series[:mid])
        second_er = sum(er_series[mid:]) / len(er_series[mid:])
        engagement_trend, engagement_change_pct = _classify_delta(
            first_er, second_er, mode="quality"
        )

    if len(perf_series) >= 4:
        mid_p = len(perf_series) // 2
        first_p = sum(perf_series[:mid_p]) / len(perf_series[:mid_p])
        second_p = sum(perf_series[mid_p:]) / len(perf_series[mid_p:])
        performance_trend, performance_change_pct = _classify_delta(
            first_p, second_p, mode="quality"
        )

    # Growth consistency: share of non-negative follower transitions (or positive halves)
    growth_consistency: float | None = None
    if len(follower_snaps) >= 3:
        non_neg = sum(
            1
            for a, b in zip(follower_snaps, follower_snaps[1:], strict=False)
            if (b.followers_count or 0) >= (a.followers_count or 0)
        )
        growth_consistency = round(non_neg / (len(follower_snaps) - 1), 4)
    elif len(perf_series) >= 4:
        non_declining = sum(
            1 for a, b in zip(perf_series, perf_series[1:], strict=False) if b >= a * 0.85
        )
        growth_consistency = round(non_declining / (len(perf_series) - 1), 4)

    traj_items = [
        GrowthTrajectoryPoint(
            snapshot_date=s.snapshot_date,
            followers_count=s.followers_count,
            views=s.views,
            reach=None if is_public else s.reach,
            likes=s.likes,
            comments=s.comments,
            engagement_rate_by_reach=None if is_public else s.engagement_rate_by_reach,
        )
        for s in ordered_snaps
    ]
    paged_traj, total_traj = paginate_list(traj_items, page=page, page_size=page_size)

    extra_limitations: list[str] = []
    if not follower_available:
        extra_limitations.append(
            "Fewer than 2 historical follower snapshots exist; historical follower counts were "
            "not invented."
        )
    if len(ordered_media) < 4:
        extra_limitations.append(
            "Engagement and cadence trend comparisons require at least 4 chronological media items."
        )

    snap_start = (
        datetime.combine(ordered_snaps[0].snapshot_date, datetime.min.time(), tzinfo=UTC)
        if ordered_snaps
        else None
    )
    snap_end = (
        datetime.combine(ordered_snaps[-1].snapshot_date, datetime.max.time(), tzinfo=UTC)
        if ordered_snaps
        else None
    )
    media_start = ordered_media[0].published_at if ordered_media else None
    media_end = ordered_media[-1].published_at if ordered_media else None
    period_start = min([t for t in (snap_start, media_start) if t is not None], default=None)
    period_end = max([t for t in (snap_end, media_end) if t is not None], default=None)

    explainability = build_explainability(
        media=ordered_media,
        sample_size_evaluated=max(len(follower_snaps), len(ordered_media)),
        include_private_insights=not is_public,
        followers_count=profile.followers_count,
        period_start_override=period_start,
        period_end_override=period_end,
        calculation_methods={
            "follower_growth": (
                "(latest_followers - starting_followers) / starting_followers across >= 2 snapshots"
            ),
            "posting_frequency_trend": (
                "Second-half vs first-half posts/week (> +5% increasing, < -5% decreasing)"
            ),
            "engagement_trend": "Second-half vs first-half chronological engagement rate delta",
        },
        extra_limitations=extra_limitations,
    )

    return GrowthAnalysisResponse(
        creator_profile_id=profile.id,
        follower_history_available=follower_available,
        follower_snapshot_count=len(follower_snaps),
        starting_followers=starting_followers,
        latest_followers=latest_followers,
        net_follower_change=net_change,
        follower_growth_rate_pct=growth_rate_pct,
        avg_daily_follower_change=avg_daily_change,
        posts_per_week_overall=posts_per_week_overall,
        previous_posts_per_week=prev_ppw,
        recent_posts_per_week=recent_ppw,
        posting_frequency_trend=posting_trend,
        engagement_trend=engagement_trend,
        engagement_change_pct=engagement_change_pct,
        performance_trend=performance_trend,
        performance_change_pct=performance_change_pct,
        growth_consistency_score=growth_consistency,
        trajectory=paged_traj,
        pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total_traj),
        provenance=provenance,
        explainability=explainability,
    )
