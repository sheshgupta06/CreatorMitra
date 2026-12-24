"""ORM models for CreatorProfile, ContentCategory, and CreatorCategory."""

import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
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
    from app.models.core import DataImportJob, DataSource, SocialAccount, User
    from app.modules.analytics.models import PerformanceHistory
    from app.modules.audience.models import AudienceInsights
    from app.modules.media.models import CreatorMedia


class ContentCategory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Canonical creator niche and topic taxonomy (shared read-only reference)."""

    __tablename__ = "content_categories"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_content_categories_slug"),
        UniqueConstraint("name", name="uq_content_categories_name"),
        Index("ix_content_categories_parent_id", "parent_category_id"),
    )

    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    parent_category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("content_categories.id", ondelete="SET NULL"),
        nullable=True,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    parent_category: Mapped["ContentCategory | None"] = relationship(
        remote_side="ContentCategory.id",
        back_populates="subcategories",
    )
    subcategories: Mapped[list["ContentCategory"]] = relationship(
        back_populates="parent_category",
    )
    creator_links: Mapped[list["CreatorCategory"]] = relationship(
        back_populates="category",
    )


class CreatorProfile(Base, UUIDPrimaryKeyMixin, CreatorDataProvenanceMixin, TimestampMixin):
    """Normalized tenant-owned creator profile snapshot anchored to a verified provenance source."""

    __tablename__ = "creator_profiles"
    __table_args__ = (
        UniqueConstraint(
            "owner_user_id",
            "source_type",
            "username",
            name="uq_creator_profiles_owner_source_username",
        ),
        CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name="valid_source_type",
        ),
        CheckConstraint(
            "account_type IS NULL OR account_type IN "
            "('creator', 'business', 'personal', 'unknown')",
            name="valid_account_type",
        ),
        CheckConstraint(
            "followers_count IS NULL OR followers_count >= 0",
            name="non_negative_followers_count",
        ),
        CheckConstraint(
            "following_count IS NULL OR following_count >= 0",
            name="non_negative_following_count",
        ),
        CheckConstraint(
            "media_count IS NULL OR media_count >= 0",
            name="non_negative_media_count",
        ),
        Index("ix_creator_profiles_owner_user_id", "owner_user_id"),
        Index("ix_creator_profiles_owner_source", "owner_user_id", "source_type"),
        Index("ix_creator_profiles_social_account_id", "social_account_id"),
        Index("ix_creator_profiles_source_id", "source_id"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    social_account_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("social_accounts.id", ondelete="SET NULL"),
        nullable=True,
    )
    import_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_import_jobs.id", ondelete="SET NULL"),
        nullable=True,
    )
    username: Mapped[str] = mapped_column(String(128), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    profile_picture_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    account_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    followers_count: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    following_count: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    media_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detected_niche: Mapped[str | None] = mapped_column(String(128), nullable=True)
    detected_category: Mapped[str | None] = mapped_column(String(128), nullable=True)

    owner: Mapped["User"] = relationship(back_populates="creator_profiles")
    social_account: Mapped["SocialAccount | None"] = relationship(
        back_populates="creator_profiles"
    )
    import_job: Mapped["DataImportJob | None"] = relationship(back_populates="creator_profiles")
    data_source: Mapped["DataSource"] = relationship(back_populates="creator_profiles")
    category_links: Mapped[list["CreatorCategory"]] = relationship(
        back_populates="creator_profile",
        cascade="all, delete-orphan",
    )
    media_items: Mapped[list["CreatorMedia"]] = relationship(
        back_populates="creator_profile",
        cascade="all, delete-orphan",
    )
    performance_snapshots: Mapped[list["PerformanceHistory"]] = relationship(
        back_populates="creator_profile",
        cascade="all, delete-orphan",
    )
    audience_insights: Mapped[list["AudienceInsights"]] = relationship(
        back_populates="creator_profile",
        cascade="all, delete-orphan",
    )


class CreatorCategory(Base, UUIDPrimaryKeyMixin, CreatorDataProvenanceMixin, TimestampMixin):
    """Tenant-scoped mapping linking a CreatorProfile to ContentCategory tags."""

    __tablename__ = "creator_categories"
    __table_args__ = (
        UniqueConstraint(
            "creator_profile_id",
            "category_id",
            name="uq_creator_categories_profile_category",
        ),
        CheckConstraint(
            "source_type IN ('user_upload', 'synthetic_demo', 'instagram_api', 'public_research')",
            name="valid_source_type",
        ),
        CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)",
            name="valid_confidence_score",
        ),
        Index("ix_creator_categories_owner_user_id", "owner_user_id"),
        Index("ix_creator_categories_profile_id", "creator_profile_id"),
        Index("ix_creator_categories_category_id", "category_id"),
        Index(
            "uq_creator_categories_single_primary",
            "creator_profile_id",
            unique=True,
            postgresql_where=text("is_primary IS TRUE"),
            sqlite_where=text("is_primary = 1"),
        ),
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
    category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("content_categories.id", ondelete="RESTRICT"),
        nullable=False,
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    confidence_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)

    creator_profile: Mapped["CreatorProfile"] = relationship(back_populates="category_links")
    category: Mapped["ContentCategory"] = relationship(back_populates="creator_links")
    data_source: Mapped["DataSource"] = relationship(back_populates="creator_categories")
