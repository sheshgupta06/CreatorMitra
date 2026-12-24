"""Pure deterministic mathematical & missing-data helpers for Creator Intelligence Engine."""

import math
import statistics
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from app.modules.intelligence.schemas import ConfidenceLevel, IntelligenceExplainability


@dataclass(frozen=True)
class MediaAnalysisInput:
    """Immutable normalized media + metric record passed into pure analyzers."""

    id: uuid.UUID
    external_media_id: str | None
    media_type: str
    media_product_type: str | None
    caption: str | None
    hashtags: tuple[str, ...]
    published_at: datetime
    views: int | None
    reach: int | None
    likes: int | None
    comments: int | None
    shares: int | None
    saves: int | None
    total_interactions: int | None
    engagement_rate_by_reach: float | None


@dataclass(frozen=True)
class ProfileAnalysisInput:
    """Immutable creator profile snapshot passed into pure analyzers."""

    id: uuid.UUID
    username: str
    display_name: str | None
    followers_count: int | None
    detected_niche: str | None
    detected_category: str | None
    assigned_categories: tuple[tuple[str, str, bool], ...]  # (slug, name, is_primary)
    source_type: str


@dataclass(frozen=True)
class PerformancePointInput:
    """Immutable chronological PerformanceHistory point passed into GrowthAnalyzer."""

    snapshot_date: date
    followers_count: int | None
    views: int | None
    reach: int | None
    likes: int | None
    comments: int | None
    shares: int | None
    saves: int | None
    engagement_rate_by_reach: float | None


def safe_mean(values: Sequence[float | int | None]) -> float | None:
    """Compute arithmetic mean over non-null values; return None when none exist."""
    present = [float(v) for v in values if v is not None]
    if not present:
        return None
    return round(sum(present) / len(present), 4)


def safe_percentile(sorted_vals: list[float], pct: float) -> float | None:
    """Linear-interpolated percentile on an already sorted non-empty float list."""
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return round(sorted_vals[0], 4)
    idx = (len(sorted_vals) - 1) * pct
    low = math.floor(idx)
    high = math.ceil(idx)
    if low == high:
        return round(sorted_vals[low], 4)
    frac = idx - low
    return round(sorted_vals[low] * (1.0 - frac) + sorted_vals[high] * frac, 4)


def compute_consistency_score(values: list[float]) -> float | None:
    """Return bounded consistency `1 / (1 + CV)` in (0, 1] when `n >= 3` and `mean > 0`."""
    if len(values) < 3:
        return None
    mean_val = sum(values) / len(values)
    if mean_val <= 0.0:
        return None
    std_val = statistics.pstdev(values)
    cv = std_val / mean_val
    return round(1.0 / (1.0 + cv), 4)


def compute_item_follower_engagement(
    item: MediaAnalysisInput,
    followers_count: int | None,
) -> float | None:
    """Calculate `(likes + comments) / followers_count` with strict NULL and zero guards."""
    if followers_count is None or followers_count <= 0:
        return None
    if item.likes is None or item.comments is None:
        return None
    return round((item.likes + item.comments) / followers_count, 6)


def compute_item_reach_engagement(
    item: MediaAnalysisInput,
    *,
    is_public_research: bool,
) -> float | None:
    """Calculate engagement rate by reach strictly excluding public_research insights."""
    if is_public_research or item.reach is None or item.reach <= 0:
        return None
    if item.engagement_rate_by_reach is not None:
        return round(item.engagement_rate_by_reach, 6)
    if item.total_interactions is not None:
        return round(item.total_interactions / item.reach, 6)
    available_parts = [
        v for v in (item.likes, item.comments, item.shares, item.saves) if v is not None
    ]
    if not available_parts:
        return None
    return round(sum(available_parts) / item.reach, 6)


def missing_metric_counts(
    media: list[MediaAnalysisInput],
    *,
    include_private_insights: bool,
) -> dict[str, int]:
    """Count NULL metrics per column across evaluated media without fabricating zeros."""
    fields = ["views", "likes", "comments"]
    if include_private_insights:
        fields.extend(["reach", "shares", "saves", "total_interactions"])
    counts: dict[str, int] = {}
    for field in fields:
        missing = sum(1 for item in media if getattr(item, field) is None)
        if missing > 0:
            counts[field] = missing
    return counts


def classify_confidence(sample_size: int, coverage_ratio: float) -> tuple[ConfidenceLevel, float]:
    """Deterministically compute confidence score and tier from sample size & coverage."""
    clamped_cov = max(0.0, min(1.0, coverage_ratio))
    if sample_size == 0 or clamped_cov == 0.0:
        return "insufficient", 0.0
    size_factor = min(1.0, sample_size / 15.0)
    score = round(0.55 * size_factor + 0.45 * clamped_cov, 4)
    if sample_size < 3 or score < 0.30:
        return "insufficient" if sample_size == 0 else "low", score
    if score < 0.55 or sample_size < 5:
        return "low", score
    if score < 0.80 or sample_size < 10:
        return "medium", score
    return "high", score


def build_explainability(
    *,
    media: list[MediaAnalysisInput],
    sample_size_evaluated: int,
    include_private_insights: bool,
    calculation_methods: dict[str, str],
    extra_limitations: list[str] | None = None,
    coverage_override: float | None = None,
    followers_count: int | None = None,
    period_start_override: datetime | None = None,
    period_end_override: datetime | None = None,
) -> IntelligenceExplainability:
    """Build standard IntelligenceExplainability disclosure for any analyzer response."""
    timestamps = [m.published_at for m in media]
    start_ts = period_start_override or (min(timestamps) if timestamps else None)
    end_ts = period_end_override or (max(timestamps) if timestamps else None)
    days = (
        max(1, (end_ts.date() - start_ts.date()).days + 1)
        if start_ts is not None and end_ts is not None
        else None
    )

    missing_counts = missing_metric_counts(
        media,
        include_private_insights=include_private_insights,
    )
    tracked_fields = 7 if include_private_insights else 3
    if coverage_override is not None:
        coverage = round(max(0.0, min(1.0, coverage_override)), 4)
    elif not media:
        coverage = 0.0
    else:
        total_cells = len(media) * tracked_fields
        missing_cells = sum(missing_counts.values())
        coverage = round(max(0.0, (total_cells - missing_cells) / total_cells), 4)

    level, conf_score = classify_confidence(len(media), coverage)
    limitations: list[str] = list(extra_limitations or [])
    if followers_count is None:
        limitations.append("followers_count is unavailable (NULL); follower-based rates omitted.")
    elif followers_count == 0:
        limitations.append("followers_count is 0; division-by-zero guarded by returning NULL.")
    if not include_private_insights:
        limitations.append(
            "public_research source excludes private Instagram Insights "
            "(reach, saves, interactions)."
        )
    if missing_counts:
        missing_str = ", ".join(f"{k}={v}" for k, v in sorted(missing_counts.items()))
        limitations.append(
            f"Missing metrics preserved as NULL (never zero-filled): {missing_str}."
        )
    if len(media) < 5:
        limitations.append(f"Small media sample size (n={len(media)}); treat trends cautiously.")

    dedup_limitations = list(dict.fromkeys(limitations))
    return IntelligenceExplainability(
        analysis_period_start=start_ts,
        analysis_period_end=end_ts,
        analysis_days=days,
        sample_size_total=len(media),
        sample_size_evaluated=sample_size_evaluated,
        missing_metrics_summary=missing_counts,
        calculation_methods=calculation_methods,
        coverage_ratio=coverage,
        confidence_level=level,
        confidence_score=conf_score,
        limitations=dedup_limitations,
    )


def paginate_list(items: list[Any], *, page: int, page_size: int) -> tuple[list[Any], int]:
    """Slice list deterministically for API pagination."""
    total = len(items)
    start = (page - 1) * page_size
    end = start + page_size
    return items[start:end], total
