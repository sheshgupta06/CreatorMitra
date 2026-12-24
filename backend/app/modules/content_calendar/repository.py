"""Owner-scoped repository for ContentCalendarEntry."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.content_calendar.models import ContentCalendarEntry


class ContentCalendarRepository:
    """Data-access layer strictly scoped to owner_user_id."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_entries(
        self,
        owner_user_id: uuid.UUID,
        *,
        creator_profile_id: uuid.UUID | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        status: str | None = None,
        content_type: str | None = None,
    ) -> list[ContentCalendarEntry]:
        stmt = select(ContentCalendarEntry).where(
            ContentCalendarEntry.owner_user_id == owner_user_id
        )
        if creator_profile_id is not None:
            stmt = stmt.where(
                ContentCalendarEntry.creator_profile_id == creator_profile_id
            )
        if start_date is not None:
            stmt = stmt.where(ContentCalendarEntry.scheduled_date >= start_date)
        if end_date is not None:
            stmt = stmt.where(ContentCalendarEntry.scheduled_date <= end_date)
        if status is not None:
            stmt = stmt.where(ContentCalendarEntry.status == status)
        if content_type is not None:
            stmt = stmt.where(ContentCalendarEntry.content_type == content_type)

        stmt = stmt.order_by(
            ContentCalendarEntry.scheduled_date.asc(),
            ContentCalendarEntry.scheduled_time.asc().nulls_last(),
            ContentCalendarEntry.created_at.desc(),
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id(
        self,
        owner_user_id: uuid.UUID,
        entry_id: uuid.UUID,
    ) -> ContentCalendarEntry | None:
        stmt = select(ContentCalendarEntry).where(
            ContentCalendarEntry.id == entry_id,
            ContentCalendarEntry.owner_user_id == owner_user_id,
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_entry(
        self,
        entry: ContentCalendarEntry,
    ) -> ContentCalendarEntry:
        self._db.add(entry)
        await self._db.flush()
        await self._db.refresh(entry)
        return entry

    async def delete_entry(self, entry: ContentCalendarEntry) -> None:
        await self._db.delete(entry)
        await self._db.flush()
