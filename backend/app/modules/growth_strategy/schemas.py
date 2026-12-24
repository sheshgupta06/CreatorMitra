"""Pydantic v2 contracts for AI Growth Strategy Engine & HTTP APIs."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import PaginationMeta, ProvenanceMetadata, ProvenanceSource

RecommendationCategory = Literal[
    "engagement_improvement",
    "content_quality",
    "content_consistency",
    "niche_clarity",
    "reel_optimization",
    "audience_engagement",
    "content_diversification",
    "posting_strategy",
]
PriorityLevel = Literal["critical", "high", "medium", "low"]
ImpactLevel = Literal["high", "medium", "low"]
EffortLevel = Literal["low", "medium", "high"]
ConfidenceLevel = Literal["insufficient", "low", "medium", "high"]
GenerationMode = Literal["ai_generated", "deterministic_fallback"]
AIProviderName = Literal["deterministic", "gemini", "openai"]
ContentIdeaFormat = Literal["REEL", "CAROUSEL", "POST"]
TaskStatus = Literal["pending", "in_progress", "completed", "skipped"]
PlanHorizon = Literal["7_day", "30_day"]
FeedbackStatus = Literal["helpful", "applied", "planned", "dismissed", "not_relevant"]


class RecommendationEvidenceItem(BaseModel):
    """Concrete numeric/provenance backing for a single recommendation."""

    model_config = ConfigDict(extra="forbid")

    metric_key: str
    observed_value: str
    source_analyzer: str
    note: str | None = None


class KPIBenchmarkItem(BaseModel):
    """Measurable KPI baseline and target improvement direction (no virality guarantees)."""

    model_config = ConfigDict(extra="forbid")

    kpi_name: str
    current_value: str
    target_direction: str
    measurement_window: str
    measurement_method: str


class RoadmapPhaseItem(BaseModel):
    """Week-by-week focus inside the 30-day growth roadmap."""

    model_config = ConfigDict(extra="forbid")

    week_number: int = Field(ge=1, le=5)
    theme: str
    objectives: list[str]
    deliverables: list[str]


class StrategyNarrativeDocument(BaseModel):
    """Structured strategy core saved inside growth_strategy_versions.summary_json."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_summary: str
    current_performance_assessment: str
    strengths: list[str]
    weaknesses: list[str]
    growth_opportunities: list[str]
    content_strategy: list[str]
    engagement_improvement_strategy: list[str]
    posting_consistency_recommendations: list[str]
    priority_actions: list[str]
    measurable_kpis: list[KPIBenchmarkItem]
    roadmap_phases: list[RoadmapPhaseItem]
    limitations: list[str]


class RecommendationFeedbackSummary(BaseModel):
    """Latest creator feedback attached to a recommendation."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    helpful: bool
    status: FeedbackStatus
    comment: str | None = None
    updated_at: datetime


class GrowthRecommendationResponse(BaseModel):
    """Serialized evidence-backed recommendation."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    strategy_version_id: uuid.UUID
    creator_profile_id: uuid.UUID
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
    source_type: ProvenanceSource
    feedback: RecommendationFeedbackSummary | None = None
    created_at: datetime


class GeneratedContentIdeaResponse(BaseModel):
    """Creator-specific personalized Reel, Carousel, or Post idea."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    strategy_version_id: uuid.UUID | None = None
    creator_profile_id: uuid.UUID
    title: str
    format_type: ContentIdeaFormat
    opening_hook: str
    video_outline: list[str]
    caption_draft: str
    cta_suggestion: str
    content_category: str
    intended_audience: str
    content_objective: str
    supporting_evidence: str
    generation_mode: GenerationMode
    ai_provider: AIProviderName
    source_type: ProvenanceSource
    created_at: datetime


class ActionPlanTaskResponse(BaseModel):
    """Trackable daily/weekly action item."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    action_plan_id: uuid.UUID
    day_number: int
    week_number: int | None = None
    title: str
    description: str
    priority: PriorityLevel
    estimated_effort_minutes: int
    status: TaskStatus
    expected_outcome: str
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ActionPlanResponse(BaseModel):
    """Persisted 7-day action plan or 30-day roadmap with tasks."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    strategy_version_id: uuid.UUID
    creator_profile_id: uuid.UUID
    plan_horizon: PlanHorizon
    title: str
    summary: str
    target_kpis: list[KPIBenchmarkItem]
    roadmap_phases: list[RoadmapPhaseItem]
    tasks: list[ActionPlanTaskResponse]
    source_type: ProvenanceSource
    created_at: datetime


class GrowthStrategyResponse(BaseModel):
    """Complete versioned AI Growth Strategy response."""

    model_config = ConfigDict(extra="forbid")

    strategy_id: uuid.UUID
    version_id: uuid.UUID
    version_number: int
    creator_profile_id: uuid.UUID
    generation_mode: GenerationMode
    ai_provider: AIProviderName
    ai_model: str | None = None
    fallback_reason: str | None = None
    sample_size: int
    confidence_level: ConfidenceLevel
    coverage_ratio: float
    analysis_period_start: datetime | None = None
    analysis_period_end: datetime | None = None
    narrative: StrategyNarrativeDocument
    recommendations: list[GrowthRecommendationResponse]
    content_ideas: list[GeneratedContentIdeaResponse]
    action_plan_7_day: ActionPlanResponse | None = None
    action_plan_30_day: ActionPlanResponse | None = None
    provenance: ProvenanceMetadata
    created_at: datetime


class GenerateGrowthStrategyRequest(BaseModel):
    """Validated request body for POST /api/v1/growth-strategy/generate."""

    model_config = ConfigDict(extra="forbid")

    creator_id: uuid.UUID | None = None
    source_type: ProvenanceSource | None = None
    start_date: date | None = None
    end_date: date | None = None
    focus_goal: str | None = Field(default=None, max_length=200)
    idea_count: int = Field(default=4, ge=1, le=8)


class GenerateContentIdeasRequest(BaseModel):
    """Validated request body for POST /api/v1/growth-strategy/content-ideas/generate."""

    model_config = ConfigDict(extra="forbid")

    creator_id: uuid.UUID | None = None
    source_type: ProvenanceSource | None = None
    count: int = Field(default=4, ge=1, le=8)
    focus_topic: str | None = Field(default=None, max_length=160)
    format_preference: ContentIdeaFormat | None = None


class UpdateTaskStatusRequest(BaseModel):
    """Validated request body for PATCH /api/v1/growth-strategy/tasks/{task_id}."""

    model_config = ConfigDict(extra="forbid")

    status: TaskStatus


class RecommendationFeedbackRequest(BaseModel):
    """Validated feedback request for POST .../recommendations/{id}/feedback."""

    model_config = ConfigDict(extra="forbid")

    helpful: bool
    status: FeedbackStatus
    comment: str | None = Field(default=None, max_length=500)


class RecommendationsListResponse(BaseModel):
    """Paginated recommendation list response."""

    model_config = ConfigDict(extra="forbid")

    strategy_id: uuid.UUID
    version_id: uuid.UUID
    creator_profile_id: uuid.UUID
    items: list[GrowthRecommendationResponse]
    pagination: PaginationMeta
    provenance: ProvenanceMetadata


class ContentIdeasListResponse(BaseModel):
    """Paginated generated content ideas response."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    items: list[GeneratedContentIdeaResponse]
    pagination: PaginationMeta
    provenance: ProvenanceMetadata


class ActionPlanBundleResponse(BaseModel):
    """Combined 7-day and 30-day active action plans response."""

    model_config = ConfigDict(extra="forbid")

    strategy_id: uuid.UUID
    version_id: uuid.UUID
    creator_profile_id: uuid.UUID
    plans: list[ActionPlanResponse]
    provenance: ProvenanceMetadata


class AIStrategyRefinementSchema(BaseModel):
    """Strict schema validated against LLM structured JSON output (never raw metrics)."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_summary: str = Field(min_length=20, max_length=1200)
    current_performance_assessment: str = Field(min_length=20, max_length=1400)
    strengths: list[str] = Field(min_length=1, max_length=6)
    weaknesses: list[str] = Field(min_length=1, max_length=6)
    growth_opportunities: list[str] = Field(min_length=1, max_length=6)
    content_strategy: list[str] = Field(min_length=1, max_length=6)
    engagement_improvement_strategy: list[str] = Field(min_length=1, max_length=6)
    posting_consistency_recommendations: list[str] = Field(min_length=1, max_length=5)
    personalized_rationale_by_category: dict[str, str] = Field(default_factory=dict)


class AIContentIdeasBatchSchema(BaseModel):
    """Strict schema validated against LLM structured JSON for content idea generation."""

    model_config = ConfigDict(extra="forbid")

    ideas: list["AIContentIdeaDraft"] = Field(min_length=1, max_length=8)


class AIContentIdeaDraft(BaseModel):
    """Single validated AI-generated content idea draft."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=5, max_length=220)
    format_type: ContentIdeaFormat
    opening_hook: str = Field(min_length=8, max_length=500)
    video_outline: list[str] = Field(min_length=2, max_length=6)
    caption_draft: str = Field(min_length=10, max_length=1500)
    cta_suggestion: str = Field(min_length=5, max_length=300)
    content_category: str = Field(min_length=2, max_length=120)
    intended_audience: str = Field(min_length=4, max_length=240)
    content_objective: str = Field(min_length=4, max_length=240)
    supporting_evidence: str = Field(min_length=6, max_length=500)
