"""Component E: Posting Pattern Analyzer with strict timestamp & sample recommendation guards."""

from collections import defaultdict
from typing import Literal

from app.modules.intelligence.analyzers.common import (
    MediaAnalysisInput,
    ProfileAnalysisInput,
    build_explainability,
    compute_consistency_score,
    compute_item_follower_engagement,
    safe_mean,
)
from app.modules.intelligence.schemas import (
    DayPatternStats,
    HourBucketStats,
    PostingPatternsResponse,
    RecommendedPostingWindow,
)
from app.schemas.common import ProvenanceMetadata

DAY_NAMES: tuple[str, ...] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

HOUR_BUCKETS: tuple[tuple[int, int, str], ...] = (
    (0, 4, "00:00-04:00 UTC"),
    (4, 8, "04:00-08:00 UTC"),
    (8, 12, "08:00-12:00 UTC"),
    (12, 16, "12:00-16:00 UTC"),
    (16, 20, "16:00-20:00 UTC"),
    (20, 24, "20:00-24:00 UTC"),
)


def _hour_bucket_label(hour: int) -> str:
    for start_h, end_h, label in HOUR_BUCKETS:
        if start_h <= hour < end_h:
            return label
    return "20:00-24:00 UTC"


def analyze_posting_patterns(
    profile: ProfileAnalysisInput,
    media: list[MediaAnalysisInput],
    *,
    provenance: ProvenanceMetadata,
) -> PostingPatternsResponse:
    """Analyze cadence, day-of-week, and UTC time buckets without unsupported timing advice."""
    is_public = profile.source_type == "public_research"
    ordered = sorted(media, key=lambda m: m.published_at)
    n = len(ordered)

    if n == 0:
        explainability = build_explainability(
            media=[],
            sample_size_evaluated=0,
            include_private_insights=not is_public,
            followers_count=profile.followers_count,
            calculation_methods={"cadence": "Inter-post gap analysis in UTC"},
            extra_limitations=["No timestamped media items exist for posting pattern analysis."],
        )
        return PostingPatternsResponse(
            creator_profile_id=profile.id,
            total_posts_analyzed=0,
            timestamp_granularity="none",
            recommendation_eligible=False,
            recommendation_blocked_reason="No media timestamps available.",
            provenance=provenance,
            explainability=explainability,
        )

    all_midnight = all(
        m.published_at.hour == 0 and m.published_at.minute == 0 and m.published_at.second == 0
        for m in ordered
    )
    granularity: Literal["timestamp", "date_only", "none"] = (
        "date_only" if all_midnight else "timestamp"
    )

    gaps_days: list[float] = []
    for prev, curr in zip(ordered, ordered[1:], strict=False):
        delta_days = max(0.0, (curr.published_at - prev.published_at).total_seconds() / 86400.0)
        gaps_days.append(round(delta_days, 4))

    total_span_days = max(
        1.0, (ordered[-1].published_at - ordered[0].published_at).total_seconds() / 86400.0
    )
    posts_per_week = round((n / total_span_days) * 7.0, 4) if n >= 2 else None
    avg_gap = safe_mean(gaps_days)
    min_gap = min(gaps_days) if gaps_days else None
    max_gap = max(gaps_days) if gaps_days else None
    cadence_consistency = compute_consistency_score([max(0.05, g) for g in gaps_days])

    by_day: dict[int, list[MediaAnalysisInput]] = defaultdict(list)
    by_bucket: dict[str, list[MediaAnalysisInput]] = defaultdict(list)
    by_day_bucket: dict[tuple[int, str], list[MediaAnalysisInput]] = defaultdict(list)

    for item in ordered:
        wd = item.published_at.weekday()
        by_day[wd].append(item)
        if not all_midnight:
            bucket = _hour_bucket_label(item.published_at.hour)
            by_bucket[bucket].append(item)
            by_day_bucket[(wd, bucket)].append(item)

    day_stats: list[DayPatternStats] = []
    for day_idx, day_name in enumerate(DAY_NAMES):
        items = by_day.get(day_idx, [])
        if not items:
            continue
        er_vals = [compute_item_follower_engagement(m, profile.followers_count) for m in items]
        day_stats.append(
            DayPatternStats(
                day_index=day_idx,
                day_name=day_name,
                post_count=len(items),
                share_ratio=round(len(items) / n, 4),
                avg_likes=safe_mean([m.likes for m in items]),
                avg_engagement_rate=safe_mean(er_vals),
            )
        )

    time_stats: list[HourBucketStats] = []
    if not all_midnight:
        for _, _, label in HOUR_BUCKETS:
            items = by_bucket.get(label, [])
            if not items:
                continue
            er_vals = [compute_item_follower_engagement(m, profile.followers_count) for m in items]
            time_stats.append(
                HourBucketStats(
                    bucket_label=label,
                    post_count=len(items),
                    share_ratio=round(len(items) / n, 4),
                    avg_likes=safe_mean([m.likes for m in items]),
                    avg_engagement_rate=safe_mean(er_vals),
                )
            )

    # Strict guard against premature best-time claims
    recommended_window: RecommendedPostingWindow | None = None
    eligible = False
    blocked_reason: str | None = None

    if all_midnight:
        blocked_reason = (
            "All media timestamps are 00:00:00 UTC (date-only granularity); hourly best-time "
            "recommendations are suppressed."
        )
    elif n < 10:
        blocked_reason = (
            f"Best posting time requires at least 10 timestamped posts with performance metrics "
            f"(available n={n})."
        )
    else:
        eligible_windows: list[tuple[int, str, int, float]] = []
        for (wd, bucket_label), items in by_day_bucket.items():
            if len(items) < 2:
                continue
            signals = [
                sig
                for m in items
                if (sig := compute_item_follower_engagement(m, profile.followers_count)) is not None
            ]
            if not signals:
                signals = [float(m.likes) for m in items if m.likes is not None]
            if len(signals) >= 2:
                eligible_windows.append((wd, bucket_label, len(items), sum(signals) / len(signals)))
        if len(eligible_windows) < 2:
            blocked_reason = (
                "Insufficient multi-window sample density (need >= 2 day/time windows with >= 2 "
                "measurable posts each)."
            )
        else:
            eligible = True
            eligible_windows.sort(key=lambda row: (-row[3], -row[2], row[0]))
            best_wd, best_bucket, support, avg_sig = eligible_windows[0]
            recommended_window = RecommendedPostingWindow(
                day_name=DAY_NAMES[best_wd],
                utc_hour_bucket=best_bucket,
                supporting_posts=support,
                avg_engagement_signal=round(avg_sig, 6),
            )

    extra_limitations: list[str] = []
    if blocked_reason:
        extra_limitations.append(blocked_reason)
    if n < 3:
        extra_limitations.append("Cadence consistency requires at least 3 timestamped posts.")

    explainability = build_explainability(
        media=ordered,
        sample_size_evaluated=n,
        include_private_insights=not is_public,
        followers_count=profile.followers_count,
        calculation_methods={
            "posts_per_week": "(total_posts / active_span_days) * 7 when n >= 2",
            "cadence_consistency": "1 / (1 + pstdev(inter_post_gaps_days) / mean(gaps)) for n >= 3",
            "best_time_guard": (
                "Requires n >= 10, intra-day timestamps, and >= 2 multi-post windows"
            ),
        },
        extra_limitations=extra_limitations,
    )

    return PostingPatternsResponse(
        creator_profile_id=profile.id,
        total_posts_analyzed=n,
        posts_per_week=posts_per_week,
        avg_days_between_posts=avg_gap,
        min_gap_days=min_gap,
        max_gap_days=max_gap,
        cadence_consistency_score=cadence_consistency,
        timestamp_granularity=granularity,
        day_wise_patterns=day_stats,
        time_wise_patterns=time_stats,
        recommendation_eligible=eligible,
        recommendation_blocked_reason=blocked_reason,
        recommended_posting_window=recommended_window,
        provenance=provenance,
        explainability=explainability,
    )
