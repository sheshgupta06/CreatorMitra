"""SQLAlchemy model for tenant-owned Content Calendar entries."""

from __future__ import annotations

import uuid
from datetime import date, time

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, String, Text, Time
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models.base import OwnerScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin


class ContentCalendarEntry(
    UUIDPrimaryKeyMixin, OwnerScopedMixin, TimestampMixin, Base
):
    """Planned or scheduled CreatorMitra content item persisted per user."""

    __tablename__ = "content_calendar_entries"
    __table_args__ = (
        CheckConstraint(
            "content_type IN ('REEL', 'CAROUSEL', 'POST', 'STORY')",
            name="valid_calendar_content_type",
        ),
        CheckConstraint(
            "status IN ('draft', 'planned', 'scheduled', 'published')",
            name="valid_calendar_status",
        ),
        Index("ix_content_calendar_entries_owner_user_id", "owner_user_id"),
        Index(
            "ix_content_calendar_entries_owner_date",
            "owner_user_id",
            "scheduled_date",
        ),
    )

    creator_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content_type: Mapped[str] = mapped_column(
        String(24), nullable=False, default="REEL"
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="planned"
    )
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    scheduled_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    caption_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    hashtags_json: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    source_idea_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
