"""SQLAlchemy model for user-saved Creator Discovery entries."""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models.base import OwnerScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin


class SavedDiscoveryCreator(
    UUIDPrimaryKeyMixin, OwnerScopedMixin, TimestampMixin, Base
):
    """Saved public creator profile in an authenticated user's Discovery list."""

    __tablename__ = "saved_discovery_creators"
    __table_args__ = (
        UniqueConstraint(
            "owner_user_id",
            "username",
            name="uq_saved_discovery_creators_owner_username",
        ),
        Index("ix_saved_discovery_creators_owner_user_id", "owner_user_id"),
    )

    creator_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    username: Mapped[str] = mapped_column(String(64), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    profile_picture_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    followers_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    following_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    media_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    niche: Mapped[str | None] = mapped_column(String(120), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="public_research"
    )
