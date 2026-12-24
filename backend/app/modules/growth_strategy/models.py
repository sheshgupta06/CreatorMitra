"""Normalized ORM models for AI Growth Strategy Engine (Milestone 5)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.core import DataSource, User
    from app.modules.creators.models import CreatorProfile


class GrowthStrategy(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Top-level growth strategy thread anchored to (owner_user_id, creator_profile_id, source)."""

    __tablename__ = "growth_strategies"
    __table_args__ = (
        UniqueConstraint(
            "creator_profile_id",
            "source_type",
            name="uq_growth_strategies_profile_source",
        ),
        CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name="valid_source_type",
        ),
        CheckConstraint("status IN ('active', 'archived')", name="valid_status"),
        CheckConstraint("latest_version_number >= 1", name="positive_version_number"),
        Index("ix_growth_strategies_owner_user_id", "owner_user_id"),
        Index("ix_growth_strategies_creator_profile_id", "creator_profile_id"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    creator_profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    latest_version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")

    owner: Mapped["User"] = relationship()
    creator_profile: Mapped["CreatorProfile"] = relationship()
    data_source: Mapped["DataSource"] = relationship()
    versions: Mapped[list["GrowthStrategyVersion"]] = relationship(
        back_populates="strategy",
        cascade="all, delete-orphan",
        order_by="GrowthStrategyVersion.version_number.desc()",
    )


class GrowthStrategyVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable snapshot of a generated strategy version with provider/fallback provenance."""

    __tablename__ = "growth_strategy_versions"
    __table_args__ = (
        UniqueConstraint(
            "strategy_id",
            "version_number",
            name="uq_growth_strategy_versions_strategy_version",
        ),
        CheckConstraint("version_number >= 1", name="positive_version"),
        CheckConstraint(
            "generation_mode IN ('ai_generated', 'deterministic_fallback')",
            name="valid_generation_mode",
        ),
        CheckConstraint(
            "ai_provider IN ('deterministic', 'gemini', 'openai')",
            name="valid_ai_provider",
        ),
        CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name="valid_source_type",
        ),
        CheckConstraint(
            "confidence_level IN ('insufficient', 'low', 'medium', 'high')",
            name="valid_confidence_level",
        ),
        CheckConstraint(
            "coverage_ratio >= 0 AND coverage_ratio <= 1",
            name="valid_coverage_ratio",
        ),
        Index("ix_growth_strategy_versions_owner_user_id", "owner_user_id"),
        Index("ix_growth_strategy_versions_strategy_id", "strategy_id"),
        Index("ix_growth_strategy_versions_profile_id", "creator_profile_id"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    strategy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("growth_strategies.id", ondelete="CASCADE"),
        nullable=False,
    )
    creator_profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    generation_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    ai_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    ai_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    fallback_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    analysis_period_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    analysis_period_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    confidence_level: Mapped[str] = mapped_column(String(32), nullable=False)
    coverage_ratio: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)

    strategy: Mapped["GrowthStrategy"] = relationship(back_populates="versions")
    recommendations: Mapped[list["GrowthRecommendation"]] = relationship(
        back_populates="strategy_version",
        cascade="all, delete-orphan",
        order_by="GrowthRecommendation.priority_score.desc()",
    )
    content_ideas: Mapped[list["GeneratedContentIdea"]] = relationship(
        back_populates="strategy_version",
    )
    action_plans: Mapped[list["ActionPlan"]] = relationship(
        back_populates="strategy_version",
        cascade="all, delete-orphan",
    )


class GrowthRecommendation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Evidence-backed prioritized growth recommendation."""

    __tablename__ = "growth_recommendations"
    __table_args__ = (
        CheckConstraint(
            "category IN ('engagement_improvement', 'content_quality', "
            "'content_consistency', 'niche_clarity', 'reel_optimization', "
            "'audience_engagement', 'content_diversification', 'posting_strategy')",
            name="valid_category",
        ),
        CheckConstraint(
            "priority IN ('critical', 'high', 'medium', 'low')",
            name="valid_priority",
        ),
        CheckConstraint("impact_level IN ('high', 'medium', 'low')", name="valid_impact"),
        CheckConstraint("effort_level IN ('low', 'medium', 'high')", name="valid_effort"),
        CheckConstraint(
            "confidence_level IN ('insufficient', 'low', 'medium', 'high')",
            name="valid_confidence",
        ),
        CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name="valid_source_type",
        ),
        Index("ix_growth_recommendations_owner_user_id", "owner_user_id"),
        Index("ix_growth_recommendations_version_id", "strategy_version_id"),
        Index("ix_growth_recommendations_profile_id", "creator_profile_id"),
        Index("ix_growth_recommendations_category", "category"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    strategy_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("growth_strategy_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    creator_profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    priority: Mapped[str] = mapped_column(String(24), nullable=False)
    priority_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    impact_level: Mapped[str] = mapped_column(String(24), nullable=False)
    effort_level: Mapped[str] = mapped_column(String(24), nullable=False)
    confidence_level: Mapped[str] = mapped_column(String(24), nullable=False)
    evidence_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    reasoning: Mapped[str] = mapped_column(Text, nullable=False)
    expected_direction: Mapped[str] = mapped_column(Text, nullable=False)
    required_action: Mapped[str] = mapped_column(Text, nullable=False)
    measurement_method: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)

    strategy_version: Mapped["GrowthStrategyVersion"] = relationship(
        back_populates="recommendations"
    )
    feedback_entries: Mapped[list["RecommendationFeedback"]] = relationship(
        back_populates="recommendation",
        cascade="all, delete-orphan",
    )


class GeneratedContentIdea(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Creator-specific personalized Reel, Carousel, or Post idea."""

    __tablename__ = "generated_content_ideas"
    __table_args__ = (
        CheckConstraint("format_type IN ('REEL', 'CAROUSEL', 'POST')", name="valid_format"),
        CheckConstraint(
            "generation_mode IN ('ai_generated', 'deterministic_fallback')",
            name="valid_generation_mode",
        ),
        CheckConstraint(
            "ai_provider IN ('deterministic', 'gemini', 'openai')",
            name="valid_ai_provider",
        ),
        CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name="valid_source_type",
        ),
        Index("ix_generated_content_ideas_owner_user_id", "owner_user_id"),
        Index("ix_generated_content_ideas_profile_id", "creator_profile_id"),
        Index("ix_generated_content_ideas_version_id", "strategy_version_id"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    strategy_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("growth_strategy_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    creator_profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    format_type: Mapped[str] = mapped_column(String(24), nullable=False)
    opening_hook: Mapped[str] = mapped_column(Text, nullable=False)
    video_outline_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    caption_draft: Mapped[str] = mapped_column(Text, nullable=False)
    cta_suggestion: Mapped[str] = mapped_column(Text, nullable=False)
    content_category: Mapped[str] = mapped_column(String(128), nullable=False)
    intended_audience: Mapped[str] = mapped_column(String(255), nullable=False)
    content_objective: Mapped[str] = mapped_column(String(255), nullable=False)
    supporting_evidence: Mapped[str] = mapped_column(Text, nullable=False)
    generation_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    ai_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)

    strategy_version: Mapped["GrowthStrategyVersion | None"] = relationship(
        back_populates="content_ideas"
    )


class ActionPlan(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Persisted 7-day action plan or 30-day roadmap anchored to a strategy version."""

    __tablename__ = "action_plans"
    __table_args__ = (
        CheckConstraint("plan_horizon IN ('7_day', '30_day')", name="valid_horizon"),
        CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name="valid_source_type",
        ),
        Index("ix_action_plans_owner_user_id", "owner_user_id"),
        Index("ix_action_plans_version_id", "strategy_version_id"),
        Index("ix_action_plans_profile_id", "creator_profile_id"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    strategy_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("growth_strategy_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    creator_profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    plan_horizon: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    target_kpis_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    roadmap_phases_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)

    strategy_version: Mapped["GrowthStrategyVersion"] = relationship(back_populates="action_plans")
    tasks: Mapped[list["ActionPlanTask"]] = relationship(
        back_populates="action_plan",
        cascade="all, delete-orphan",
        order_by="ActionPlanTask.day_number.asc()",
    )


class ActionPlanTask(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Trackable daily/weekly action task inside a 7-day or 30-day action plan."""

    __tablename__ = "action_plan_tasks"
    __table_args__ = (
        CheckConstraint("day_number >= 1 AND day_number <= 30", name="valid_day_number"),
        CheckConstraint(
            "week_number IS NULL OR (week_number >= 1 AND week_number <= 5)",
            name="valid_week_number",
        ),
        CheckConstraint(
            "priority IN ('critical', 'high', 'medium', 'low')",
            name="valid_priority",
        ),
        CheckConstraint("estimated_effort_minutes >= 5", name="valid_effort_minutes"),
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'skipped')",
            name="valid_status",
        ),
        Index("ix_action_plan_tasks_owner_user_id", "owner_user_id"),
        Index("ix_action_plan_tasks_action_plan_id", "action_plan_id"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    action_plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("action_plans.id", ondelete="CASCADE"),
        nullable=False,
    )
    day_number: Mapped[int] = mapped_column(Integer, nullable=False)
    week_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(24), nullable=False)
    estimated_effort_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    expected_outcome: Mapped[str] = mapped_column(Text, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    action_plan: Mapped["ActionPlan"] = relationship(back_populates="tasks")


class RecommendationFeedback(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Owner feedback record on individual growth recommendations."""

    __tablename__ = "recommendation_feedback"
    __table_args__ = (
        UniqueConstraint(
            "owner_user_id",
            "recommendation_id",
            name="uq_recommendation_feedback_owner_rec",
        ),
        CheckConstraint(
            "status IN ('helpful', 'applied', 'planned', 'dismissed', 'not_relevant')",
            name="valid_status",
        ),
        Index("ix_recommendation_feedback_owner_user_id", "owner_user_id"),
        Index("ix_recommendation_feedback_rec_id", "recommendation_id"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("growth_recommendations.id", ondelete="CASCADE"),
        nullable=False,
    )
    helpful: Mapped[bool] = mapped_column(Boolean, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    recommendation: Mapped["GrowthRecommendation"] = relationship(
        back_populates="feedback_entries"
    )
