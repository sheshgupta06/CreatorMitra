"""Shared SQLAlchemy mixins enforcing UUIDv4 keys, UTC timestamps, ownership, and provenance."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

CREATOR_PROVENANCE_SOURCES: tuple[str, ...] = (
    "user_upload",
    "synthetic_demo",
    "instagram_api",
    "public_research",
)

PROVENANCE_TO_DATA_SOURCE_TYPE: dict[str, str] = {
    "user_upload": "user_upload",
    "synthetic_demo": "synthetic_demo",
    "instagram_api": "meta_api",
    "public_research": "public_dataset",
}


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(UTC)


class UUIDPrimaryKeyMixin:
    """UUIDv4 primary key mixin to prevent enumerable IDs."""

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )


class TimestampMixin:
    """UTC created_at and updated_at columns."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )


class OwnerScopedMixin:
    """Single-tenant owner isolation column referencing users.id."""

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )


class ProvenanceMixin:
    """Mandatory data provenance fields per DATABASE_SCHEMA.md and DATA_DICTIONARY.md."""

    source_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    license_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    data_freshness: Mapped[str] = mapped_column(String(64), nullable=False)


class CreatorDataProvenanceMixin:
    """Relational provenance columns linking creator entities strictly to data_sources."""

    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    external_source_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    license_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    data_freshness: Mapped[str] = mapped_column(String(64), nullable=False)
