"""Pydantic v2 response contracts for Creator Intelligence Engine endpoints."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import PaginationMeta, ProvenanceMetadata

ConfidenceLevel = Literal["insufficient", "low", "medium", "high"]
TrendDirection = Literal[
    "improving",
    "increasing",
    "stable",
    "decreasing",
    "declining",
    "insufficient_data",
]


class IntelligenceExplainability(BaseModel):
    """Mandatory explainability and missing-data disclosure envelope."""

    model_config = ConfigDict(extra="forbid")

    analysis_period_start: datetime | None = None
    analysis_period_end: datetime | None = None
    analysis_days: int | None = None
    sample_size_total: int = Field(ge=0)
    sample_size_evaluated: int = Field(ge=0)
    missing_metrics_summary: dict[str, int] = Field(default_factory=dict)
    calculation_methods: dict[str, str] = Field(default_factory=dict)
    coverage_ratio: float = Field(ge=0.0, le=1.0)
    confidence_level: ConfidenceLevel
    confidence_score: float = Field(ge=0.0, le=1.0)
    limitations: list[str] = Field(default_factory=list)


class FormatEngagementStats(BaseModel):
    """Engagement statistics aggregated strictly from non-null records."""

    model_config = ConfigDict(extra="forbid")

    item_count: int = Field(ge=0)
    measurable_count: int = Field(ge=0)
    avg_likes: float | None = None
    avg_comments: float | None = None
    avg_shares: float | None = None
    avg_saves: float | None = None
    avg_views: float | None = None
    avg_reach: float | None = None
    avg_engagement_rate_by_followers: float | None = None
    avg_engagement_rate_by_reach: float | None = None


class MediaEngagementItem(BaseModel):
    """Per-item engagement breakdown preserving NULL for unavailable fields."""

    model_config = ConfigDict(extra="forbid")

    media_id: uuid.UUID
    external_media_id: str | None = None
    media_type: str
    media_product_type: str | None = None
    published_at: datetime
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None
    saves: int | None = None
    views: int | None = None
    reach: int | None = None
    engagement_rate_by_followers: float | None = None
    engagement_rate_by_reach: float | None = None


class EngagementAnalysisResponse(BaseModel):
    """Response for GET /api/v1/intelligence/engagement."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    username: str
    followers_count: int | None = None
    overall: FormatEngagementStats
    posts: FormatEngagementStats
    reels: FormatEngagementStats
    engagement_consistency_score: float | None = None
    consistency_basis: str | None = None
    items: list[MediaEngagementItem] = Field(default_factory=list)
    provenance: ProvenanceMetadata
    explainability: IntelligenceExplainability


class RankedMediaPerformanceItem(BaseModel):
    """Ranked media item evaluated strictly from available non-fabricated metrics."""

    model_config = ConfigDict(extra="forbid")

    rank: int | None = None
    media_id: uuid.UUID
    external_media_id: str | None = None
    media_type: str
    media_product_type: str | None = None
    caption_preview: str | None = None
    matched_category: str
    published_at: datetime
    performance_index: float | None = None
    tier: Literal["top", "average", "underperforming", "unmeasurable"]
    likes: int | None = None
    comments: int | None = None
    views: int | None = None
    reach: int | None = None
    saves: int | None = None
    engagement_rate_by_followers: float | None = None
    engagement_rate_by_reach: float | None = None
    signals_used: list[str] = Field(default_factory=list)


class FormatPerformanceSummary(BaseModel):
    """Content format comparison across IMAGE, VIDEO, CAROUSEL_ALBUM, and REELS."""

    model_config = ConfigDict(extra="forbid")

    format_key: str
    item_count: int = Field(ge=0)
    avg_performance_index: float | None = None
    avg_likes: float | None = None
    avg_comments: float | None = None
    avg_views: float | None = None
    avg_engagement_rate_by_followers: float | None = None


class CategoryPerformanceBucket(BaseModel):
    """Category-level performance metrics."""

    model_config = ConfigDict(extra="forbid")

    category_slug: str
    category_name: str
    item_count: int = Field(ge=0)
    share_ratio: float = Field(ge=0.0, le=1.0)
    avg_likes: float | None = None
    avg_comments: float | None = None
    avg_views: float | None = None
    avg_performance_index: float | None = None
    avg_engagement_rate_by_followers: float | None = None


class PerformanceDistributionSummary(BaseModel):
    """Quartiles and tier breakdown across measurable media."""

    model_config = ConfigDict(extra="forbid")

    measurable_count: int = Field(ge=0)
    unmeasurable_count: int = Field(ge=0)
    min_score: float | None = None
    p25_score: float | None = None
    median_score: float | None = None
    p75_score: float | None = None
    max_score: float | None = None
    top_count: int = Field(ge=0)
    average_count: int = Field(ge=0)
    underperforming_count: int = Field(ge=0)


class ContentPerformanceResponse(BaseModel):
    """Response for GET /api/v1/intelligence/content-performance."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    best_posts: list[RankedMediaPerformanceItem] = Field(default_factory=list)
    best_reels: list[RankedMediaPerformanceItem] = Field(default_factory=list)
    underperforming_content: list[RankedMediaPerformanceItem] = Field(default_factory=list)
    top_categories: list[CategoryPerformanceBucket] = Field(default_factory=list)
    format_performance: list[FormatPerformanceSummary] = Field(default_factory=list)
    distribution: PerformanceDistributionSummary
    ranked_items: list[RankedMediaPerformanceItem] = Field(default_factory=list)
    pagination: PaginationMeta
    provenance: ProvenanceMetadata
    explainability: IntelligenceExplainability


class GrowthTrajectoryPoint(BaseModel):
    """Chronological point from PerformanceHistory snapshots."""

    model_config = ConfigDict(extra="forbid")

    snapshot_date: date
    followers_count: int | None = None
    views: int | None = None
    reach: int | None = None
    likes: int | None = None
    comments: int | None = None
    engagement_rate_by_reach: float | None = None


class GrowthAnalysisResponse(BaseModel):
    """Response for GET /api/v1/intelligence/growth."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    follower_history_available: bool
    follower_snapshot_count: int = Field(ge=0)
    starting_followers: int | None = None
    latest_followers: int | None = None
    net_follower_change: int | None = None
    follower_growth_rate_pct: float | None = None
    avg_daily_follower_change: float | None = None
    posts_per_week_overall: float | None = None
    previous_posts_per_week: float | None = None
    recent_posts_per_week: float | None = None
    posting_frequency_trend: TrendDirection
    engagement_trend: TrendDirection
    engagement_change_pct: float | None = None
    performance_trend: TrendDirection
    performance_change_pct: float | None = None
    growth_consistency_score: float | None = None
    trajectory: list[GrowthTrajectoryPoint] = Field(default_factory=list)
    pagination: PaginationMeta
    provenance: ProvenanceMetadata
    explainability: IntelligenceExplainability


class ContentCategoriesResponse(BaseModel):
    """Response for GET /api/v1/intelligence/content-categories."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    declared_niche: str | None = None
    declared_category: str | None = None
    dominant_categories: list[CategoryPerformanceBucket] = Field(default_factory=list)
    category_engagement: list[CategoryPerformanceBucket] = Field(default_factory=list)
    niche_consistency_score: float | None = None
    herfindahl_concentration: float | None = None
    categorized_media_count: int = Field(ge=0)
    uncategorized_media_count: int = Field(ge=0)
    pagination: PaginationMeta
    provenance: ProvenanceMetadata
    explainability: IntelligenceExplainability


class DayPatternStats(BaseModel):
    """Day-of-week posting volume and available performance."""

    model_config = ConfigDict(extra="forbid")

    day_index: int = Field(ge=0, le=6)
    day_name: str
    post_count: int = Field(ge=0)
    share_ratio: float = Field(ge=0.0, le=1.0)
    avg_likes: float | None = None
    avg_engagement_rate: float | None = None


class HourBucketStats(BaseModel):
    """4-hour UTC window posting summary."""

    model_config = ConfigDict(extra="forbid")

    bucket_label: str
    post_count: int = Field(ge=0)
    share_ratio: float = Field(ge=0.0, le=1.0)
    avg_likes: float | None = None
    avg_engagement_rate: float | None = None


class RecommendedPostingWindow(BaseModel):
    """Best day/window emitted ONLY when sufficient intra-day timestamps and samples exist."""

    model_config = ConfigDict(extra="forbid")

    day_name: str
    utc_hour_bucket: str
    supporting_posts: int = Field(ge=2)
    avg_engagement_signal: float


class PostingPatternsResponse(BaseModel):
    """Response for GET /api/v1/intelligence/posting-patterns."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    total_posts_analyzed: int = Field(ge=0)
    posts_per_week: float | None = None
    avg_days_between_posts: float | None = None
    min_gap_days: float | None = None
    max_gap_days: float | None = None
    cadence_consistency_score: float | None = None
    timestamp_granularity: Literal["timestamp", "date_only", "none"]
    day_wise_patterns: list[DayPatternStats] = Field(default_factory=list)
    time_wise_patterns: list[HourBucketStats] = Field(default_factory=list)
    recommendation_eligible: bool
    recommendation_blocked_reason: str | None = None
    recommended_posting_window: RecommendedPostingWindow | None = None
    provenance: ProvenanceMetadata
    explainability: IntelligenceExplainability


class ScoreDimensionDetail(BaseModel):
    """Individual explainable dimension contributing to Creator Intelligence Score."""

    model_config = ConfigDict(extra="forbid")

    dimension_key: str
    label: str
    configured_weight: float = Field(ge=0.0, le=1.0)
    effective_weight: float = Field(ge=0.0, le=1.0)
    available: bool
    subscore: float | None = Field(default=None, ge=0.0, le=100.0)
    formula: str
    rationale: str


class CreatorScoreResponse(BaseModel):
    """Response for GET /api/v1/intelligence/creator-score."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    overall_score: float | None = Field(default=None, ge=0.0, le=100.0)
    score_band: Literal["excellent", "strong", "developing", "early", "insufficient_data"]
    insufficient_data: bool
    official_metric_disclaimer: str
    data_coverage_pct: float = Field(ge=0.0, le=100.0)
    dimensions: list[ScoreDimensionDetail] = Field(default_factory=list)
    provenance: ProvenanceMetadata
    explainability: IntelligenceExplainability


class IntelligenceOverviewResponse(BaseModel):
    """Unified summary response for GET /api/v1/intelligence/overview."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    username: str
    display_name: str | None = None
    followers_count: int | None = None
    engagement: EngagementAnalysisResponse
    content_performance: ContentPerformanceResponse
    growth: GrowthAnalysisResponse
    categories: ContentCategoriesResponse
    posting_patterns: PostingPatternsResponse
    creator_score: CreatorScoreResponse
    provenance: ProvenanceMetadata
    explainability: IntelligenceExplainability


class ContentAnalyzeRequest(BaseModel):
    """Input for POST /api/v1/intelligence/analyze-content."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID | None = None
    media_id: uuid.UUID | None = None
    content_url: str | None = Field(default=None, max_length=512)
    caption: str | None = Field(default=None, max_length=2200)
    content_type: Literal["REEL", "POST", "CAROUSEL", "UPLOAD"] = "REEL"


class ContentOptimizationItem(BaseModel):
    """AI-generated optimization recommendation clearly marked as AI-generated."""

    model_config = ConfigDict(extra="forbid")

    category: Literal["hook", "hashtags", "cta", "follow_up"]
    title: str
    suggestion: str
    is_ai_generated: bool = True


class ContentAnalyzeResponse(BaseModel):
    """Structured content analysis preserving NULL for unavailable metrics."""

    model_config = ConfigDict(extra="forbid")

    media_id: uuid.UUID | None = None
    content_type: str
    content_url: str | None = None
    caption: str
    published_at: str | None = None
    metrics: dict[str, int | float | None]
    caption_analysis: dict[str, str | int | bool | list[str]]
    hashtag_analysis: dict[str, str | int | list[str]]
    strengths: list[str]
    weaknesses: list[str]
    ai_optimizations: list[ContentOptimizationItem]
    is_ai_generated_summary: bool = True
    disclaimer: str = (
        "Qualitative strengths, weaknesses, and optimization suggestions are AI-assisted "
        "evaluations based on available caption, hashtag, and structural signals. "
        "Missing engagement metrics are never fabricated."
    )

