"""ORM model for AudienceInsights enforcing permission-aware and source-isolated storage."""

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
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
    from app.models.core import DataSource, SocialAccount
    from app.modules.creators.models import CreatorProfile


class AudienceInsights(Base, UUIDPrimaryKeyMixin, CreatorDataProvenanceMixin, TimestampMixin):
    """Creator audience breakdown metrics strictly isolated from public_research datasets."""

    __tablename__ = "audience_insights"
    __table_args__ = (
        UniqueConstraint(
            "creator_profile_id",
            "metric_name",
            "breakdown_type",
            "period",
            "source_type",
            name="uq_audience_insights_profile_metric_breakdown_period_source",
        ),
        CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api')",
            name="valid_source_type",
        ),
        CheckConstraint(
            "breakdown_type IN ('age_gender', 'country', 'city', 'online_followers', 'locale')",
            name="valid_breakdown_type",
        ),
        CheckConstraint(
            "availability_status IN "
            "('available', 'insufficient_followers', 'permission_missing', 'unavailable')",
            name="valid_availability_status",
        ),
        Index("ix_audience_insights_owner_user_id", "owner_user_id"),
        Index(
            "ix_audience_insights_profile_metric",
            "creator_profile_id",
            "metric_name",
            "breakdown_type",
        ),
        Index("ix_audience_insights_social_account_id", "social_account_id"),
        Index("ix_audience_insights_source_id", "source_id"),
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
    social_account_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("social_accounts.id", ondelete="SET NULL"),
        nullable=True,
    )
    metric_name: Mapped[str] = mapped_column(String(64), nullable=False)
    breakdown_type: Mapped[str] = mapped_column(String(32), nullable=False)
    breakdown_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    availability_status: Mapped[str] = mapped_column(String(32), nullable=False)
    period: Mapped[str] = mapped_column(String(32), nullable=False)

    creator_profile: Mapped["CreatorProfile"] = relationship(back_populates="audience_insights")
    social_account: Mapped["SocialAccount | None"] = relationship(
        back_populates="audience_insights"
    )
    data_source: Mapped["DataSource"] = relationship(back_populates="audience_insights")
