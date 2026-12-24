"""ORM model for PerformanceHistory tracking profile and media trend snapshots."""

import uuid
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Numeric,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.base import (
    CreatorDataProvenanceMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)

if TYPE_CHECKING:
    from app.models.core import DataSource
    from app.modules.creators.models import CreatorProfile
    from app.modules.media.models import CreatorMedia


class PerformanceHistory(Base, UUIDPrimaryKeyMixin, CreatorDataProvenanceMixin, TimestampMixin):
    """Daily or point-in-time snapshot of creator/media performance strictly separated by source."""

    __tablename__ = "performance_history"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name="valid_source_type",
        ),
        CheckConstraint(
            "source_type != 'public_research' OR "
            "(reach IS NULL AND saves IS NULL AND total_interactions IS NULL)",
            name="no_private_insights_in_public_research",
        ),
        CheckConstraint(
            "followers_count IS NULL OR followers_count >= 0",
            name="non_negative_followers_count",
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
        Index(
            "uq_performance_history_media_date_source",
            "media_id",
            "snapshot_date",
            "source_type",
            unique=True,
            postgresql_where=text("media_id IS NOT NULL"),
            sqlite_where=text("media_id IS NOT NULL"),
        ),
        Index(
            "uq_performance_history_profile_date_source",
            "creator_profile_id",
            "snapshot_date",
            "source_type",
            unique=True,
            postgresql_where=text("media_id IS NULL"),
            sqlite_where=text("media_id IS NULL"),
        ),
        Index("ix_performance_history_owner_user_id", "owner_user_id"),
        Index(
            "ix_performance_history_profile_date",
            "creator_profile_id",
            "snapshot_date",
        ),
        Index("ix_performance_history_owner_source", "owner_user_id", "source_type"),
        Index("ix_performance_history_source_id", "source_id"),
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
    media_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_media.id", ondelete="CASCADE"),
        nullable=True,
    )
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False)
    followers_count: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    views: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    reach: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    likes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    comments: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    shares: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    saves: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    total_interactions: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    engagement_rate_by_reach: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)

    creator_profile: Mapped["CreatorProfile"] = relationship(
        back_populates="performance_snapshots"
    )
    media: Mapped["CreatorMedia | None"] = relationship(back_populates="performance_snapshots")
    data_source: Mapped["DataSource"] = relationship(back_populates="performance_snapshots")
