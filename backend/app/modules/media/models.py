"""ORM models for CreatorMedia and MediaMetrics with strict NULL and provenance rules."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.base import (
    CreatorDataProvenanceMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)

if TYPE_CHECKING:
    from app.models.core import DataImportJob, DataSource, User
    from app.modules.analytics.models import PerformanceHistory
    from app.modules.creators.models import CreatorProfile


class CreatorMedia(Base, UUIDPrimaryKeyMixin, CreatorDataProvenanceMixin, TimestampMixin):
    """Normalized Instagram post or Reel owned strictly by a tenant CreatorProfile."""

    __tablename__ = "creator_media"
    __table_args__ = (
        UniqueConstraint(
            "creator_profile_id",
            "source_type",
            "dedup_key",
            name="uq_creator_media_profile_source_dedup",
        ),
        CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name="valid_source_type",
        ),
        CheckConstraint(
            "media_type IN ('IMAGE', 'VIDEO', 'CAROUSEL_ALBUM')",
            name="valid_media_type",
        ),
        CheckConstraint(
            "media_product_type IS NULL OR media_product_type IN ('FEED', 'REELS', 'STORY', 'AD')",
            name="valid_media_product_type",
        ),
        CheckConstraint(
            "video_duration_seconds IS NULL OR video_duration_seconds >= 0",
            name="non_negative_duration",
        ),
        Index(
            "uq_creator_media_owner_source_external_id",
            "owner_user_id",
            "source_type",
            "external_media_id",
            unique=True,
            postgresql_where=text("external_media_id IS NOT NULL"),
            sqlite_where=text("external_media_id IS NOT NULL"),
        ),
        Index("ix_creator_media_owner_user_id", "owner_user_id"),
        Index("ix_creator_media_owner_source", "owner_user_id", "source_type"),
        Index("ix_creator_media_profile_published", "creator_profile_id", "published_at"),
        Index("ix_creator_media_source_id", "source_id"),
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
    import_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_import_jobs.id", ondelete="SET NULL"),
        nullable=True,
    )
    external_media_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    shortcode: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dedup_key: Mapped[str] = mapped_column(String(128), nullable=False)
    media_type: Mapped[str] = mapped_column(String(32), nullable=False)
    media_product_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    hashtags: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    permalink: Mapped[str | None] = mapped_column(Text, nullable=True)
    video_duration_seconds: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    owner: Mapped["User"] = relationship(back_populates="creator_media")
    creator_profile: Mapped["CreatorProfile"] = relationship(back_populates="media_items")
    import_job: Mapped["DataImportJob | None"] = relationship(back_populates="creator_media")
    data_source: Mapped["DataSource"] = relationship(back_populates="creator_media")
    metrics: Mapped["MediaMetrics | None"] = relationship(
        back_populates="media",
        cascade="all, delete-orphan",
        uselist=False,
    )
    performance_snapshots: Mapped[list["PerformanceHistory"]] = relationship(
        back_populates="media",
        cascade="all, delete-orphan",
    )


class MediaMetrics(Base, UUIDPrimaryKeyMixin, CreatorDataProvenanceMixin, TimestampMixin):
    """Latest normalized metrics per CreatorMedia; missing metrics remain NULL, never zero."""

    __tablename__ = "media_metrics"
    __table_args__ = (
        UniqueConstraint("media_id", name="uq_media_metrics_media_id"),
        CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name="valid_source_type",
        ),
        CheckConstraint(
            "source_type != 'public_research' OR "
            "(reach IS NULL AND saves IS NULL AND total_interactions IS NULL)",
            name="no_private_insights_in_public_research",
        ),
        CheckConstraint("views IS NULL OR views >= 0", name="non_negative_views"),
        CheckConstraint("reach IS NULL OR reach >= 0", name="non_negative_reach"),
        CheckConstraint("likes IS NULL OR likes >= 0", name="non_negative_likes"),
        CheckConstraint("comments IS NULL OR comments >= 0", name="non_negative_comments"),
        CheckConstraint("shares IS NULL OR shares >= 0", name="non_negative_shares"),
        CheckConstraint("saves IS NULL OR saves >= 0", name="non_negative_saves"),
        CheckConstraint(
            "total_interactions IS NULL OR total_interactions >= 0",
            name="non_negative_total_interactions",
        ),
        CheckConstraint(
            "engagement_rate_by_reach IS NULL OR engagement_rate_by_reach >= 0",
            name="non_negative_engagement_rate",
        ),
        CheckConstraint(
            "save_rate IS NULL OR save_rate >= 0",
            name="non_negative_save_rate",
        ),
        Index("ix_media_metrics_owner_user_id", "owner_user_id"),
        Index("ix_media_metrics_owner_source", "owner_user_id", "source_type"),
        Index("ix_media_metrics_source_id", "source_id"),
    )

    media_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_media.id", ondelete="CASCADE"),
        nullable=False,
    )
    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    views: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    reach: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    likes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    comments: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    shares: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    saves: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    total_interactions: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    engagement_rate_by_reach: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    save_rate: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    availability_notes: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    media: Mapped["CreatorMedia"] = relationship(back_populates="metrics")
    data_source: Mapped["DataSource"] = relationship(back_populates="media_metrics")
