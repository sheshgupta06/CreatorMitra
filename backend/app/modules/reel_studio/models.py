"""Normalized PostgreSQL ORM models for AI Reel Studio (Milestone 6)."""

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.core import User
    from app.modules.creators.models import CreatorProfile


class CreatorBrandVoice(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-creator brand voice & writing preferences scoped strictly by owner_user_id."""

    __tablename__ = "creator_brand_voice"
    __table_args__ = (
        UniqueConstraint(
            "owner_user_id",
            "creator_profile_id",
            name="uq_creator_brand_voice_owner_profile",
        ),
        CheckConstraint(
            "language_preference IN ('english', 'hindi', 'hinglish')",
            name="valid_language_preference",
        ),
        Index("ix_creator_brand_voice_owner_user_id", "owner_user_id"),
        Index("ix_creator_brand_voice_profile_id", "creator_profile_id"),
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
    brand_personality: Mapped[str] = mapped_column(String(200), nullable=False)
    preferred_tone: Mapped[str] = mapped_column(String(80), nullable=False)
    language_preference: Mapped[str] = mapped_column(String(24), nullable=False, default="english")
    audience_type: Mapped[str] = mapped_column(String(200), nullable=False)
    words_to_use_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    words_to_avoid_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    writing_style: Mapped[str] = mapped_column(Text, nullable=False)

    owner: Mapped["User"] = relationship()
    creator_profile: Mapped["CreatorProfile"] = relationship()


class ReelProject(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Editable saved/draft Reel Studio workspace item inside the creator's Content Library."""

    __tablename__ = "reel_projects"
    __table_args__ = (
        CheckConstraint(
            "content_type IN ('reel_script', 'reel_idea', 'hook_pack', 'caption_pack', "
            "'hashtag_pack', 'scene_plan', 'repurposed_content')",
            name="valid_content_type",
        ),
        CheckConstraint(
            "status IN ('draft', 'saved', 'archived')",
            name="valid_status",
        ),
        CheckConstraint(
            "duration_seconds IN (15, 30, 45, 60)",
            name="valid_duration_seconds",
        ),
        CheckConstraint(
            "language IN ('english', 'hindi', 'hinglish')",
            name="valid_language",
        ),
        CheckConstraint(
            "generation_mode IN ('ai_generated', 'deterministic_fallback', 'user_edited')",
            name="valid_generation_mode",
        ),
        CheckConstraint(
            "ai_provider IN ('deterministic', 'gemini', 'openai', 'manual')",
            name="valid_ai_provider",
        ),
        CheckConstraint(
            "source_type IS NULL OR source_type IN "
            "('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name="valid_source_type",
        ),
        CheckConstraint("latest_version_number >= 1", name="positive_version_number"),
        Index("ix_reel_projects_owner_user_id", "owner_user_id"),
        Index("ix_reel_projects_profile_id", "creator_profile_id"),
        Index("ix_reel_projects_status", "status"),
        Index("ix_reel_projects_category", "content_category"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    creator_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    topic: Mapped[str] = mapped_column(String(220), nullable=False)
    content_category: Mapped[str] = mapped_column(String(120), nullable=False)
    content_type: Mapped[str] = mapped_column(String(32), nullable=False, default="reel_script")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    target_audience: Mapped[str] = mapped_column(String(220), nullable=False)
    content_objective: Mapped[str] = mapped_column(String(220), nullable=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    language: Mapped[str] = mapped_column(String(24), nullable=False, default="english")
    tone: Mapped[str] = mapped_column(String(64), nullable=False, default="educational")
    content_format: Mapped[str] = mapped_column(String(64), nullable=False, default="REEL")
    cta_preference: Mapped[str] = mapped_column(
        String(200), nullable=False, default="save_and_share"
    )
    brief_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    current_content_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    latest_version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    generation_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="deterministic_fallback"
    )
    ai_provider: Mapped[str] = mapped_column(String(32), nullable=False, default="deterministic")
    ai_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    fallback_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    owner: Mapped["User"] = relationship()
    creator_profile: Mapped["CreatorProfile | None"] = relationship()
    versions: Mapped[list["ReelContentVersion"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ReelContentVersion.version_number.desc()",
    )
    assets: Mapped[list["GeneratedContentAsset"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )


class ReelContentVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable snapshot of each generated or user-edited Reel Studio project revision."""

    __tablename__ = "reel_content_versions"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "version_number",
            name="uq_reel_content_versions_project_version",
        ),
        CheckConstraint("version_number >= 1", name="positive_version"),
        CheckConstraint(
            "generation_mode IN ('ai_generated', 'deterministic_fallback', 'user_edited')",
            name="valid_generation_mode",
        ),
        CheckConstraint(
            "ai_provider IN ('deterministic', 'gemini', 'openai', 'manual')",
            name="valid_ai_provider",
        ),
        Index("ix_reel_content_versions_owner_user_id", "owner_user_id"),
        Index("ix_reel_content_versions_project_id", "project_id"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("reel_projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    brief_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    content_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    generation_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    ai_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    ai_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    fallback_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    change_note: Mapped[str | None] = mapped_column(String(240), nullable=True)

    project: Mapped["ReelProject"] = relationship(back_populates="versions")


class GeneratedContentAsset(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Searchable granular Reel Studio asset (ideas, hooks, captions, hashtags, scenes)."""

    __tablename__ = "generated_content_assets"
    __table_args__ = (
        CheckConstraint(
            "asset_type IN ('idea', 'hook', 'script', 'caption', 'hashtags', "
            "'scene_plan', 'voiceover', 'repurpose')",
            name="valid_asset_type",
        ),
        CheckConstraint(
            "status IN ('draft', 'saved', 'archived')",
            name="valid_status",
        ),
        CheckConstraint(
            "language IN ('english', 'hindi', 'hinglish')",
            name="valid_language",
        ),
        CheckConstraint(
            "generation_mode IN ('ai_generated', 'deterministic_fallback', 'user_edited')",
            name="valid_generation_mode",
        ),
        CheckConstraint(
            "ai_provider IN ('deterministic', 'gemini', 'openai', 'manual')",
            name="valid_ai_provider",
        ),
        Index("ix_generated_content_assets_owner_user_id", "owner_user_id"),
        Index("ix_generated_content_assets_project_id", "project_id"),
        Index("ix_generated_content_assets_type_status", "asset_type", "status"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("reel_projects.id", ondelete="CASCADE"),
        nullable=True,
    )
    creator_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    asset_type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    topic: Mapped[str] = mapped_column(String(220), nullable=False)
    content_category: Mapped[str] = mapped_column(String(120), nullable=False)
    language: Mapped[str] = mapped_column(String(24), nullable=False, default="english")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="saved")
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    generation_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    ai_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    ai_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    fallback_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    project: Mapped["ReelProject | None"] = relationship(back_populates="assets")


class ContentGenerationJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Auditable generation telemetry log per tenant request (never stores secrets)."""

    __tablename__ = "content_generation_jobs"
    __table_args__ = (
        CheckConstraint(
            "workflow_type IN ('ideas', 'hooks', 'script', 'captions', 'hashtags', "
            "'scenes', 'voiceover', 'repurpose')",
            name="valid_workflow_type",
        ),
        CheckConstraint(
            "status IN ('completed', 'failed')",
            name="valid_status",
        ),
        CheckConstraint(
            "generation_mode IN ('ai_generated', 'deterministic_fallback')",
            name="valid_generation_mode",
        ),
        CheckConstraint(
            "ai_provider IN ('deterministic', 'gemini', 'openai')",
            name="valid_ai_provider",
        ),
        CheckConstraint("duration_ms >= 0", name="non_negative_duration_ms"),
        Index("ix_content_generation_jobs_owner_user_id", "owner_user_id"),
        Index("ix_content_generation_jobs_workflow", "workflow_type"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    creator_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("reel_projects.id", ondelete="SET NULL"),
        nullable=True,
    )
    workflow_type: Mapped[str] = mapped_column(String(32), nullable=False)
    input_brief_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="completed")
    generation_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    ai_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    ai_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    fallback_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
