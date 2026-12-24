"""Service layer for Content Calendar management."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import cast

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.modules.content_calendar.models import ContentCalendarEntry
from app.modules.content_calendar.repository import ContentCalendarRepository
from app.modules.content_calendar.schemas import (
    CalendarContentType,
    CalendarCounts,
    CalendarEntryCreate,
    CalendarEntryListResponse,
    CalendarEntryResponse,
    CalendarEntryUpdate,
    CalendarImportIdeasRequest,
    CalendarImportIdeasResponse,
    CalendarStatus,
)
from app.modules.creators.models import CreatorProfile
from app.modules.growth_strategy.models import GeneratedContentIdea


def _to_response(entry: ContentCalendarEntry) -> CalendarEntryResponse:
    return CalendarEntryResponse(
        id=entry.id,
        creator_profile_id=entry.creator_profile_id,
        title=entry.title,
        content_type=cast(CalendarContentType, entry.content_type),
        status=cast(CalendarStatus, entry.status),
        scheduled_date=entry.scheduled_date,
        scheduled_time=entry.scheduled_time,
        caption_notes=entry.caption_notes,
        hashtags=list(entry.hashtags_json or []),
        source_idea_id=entry.source_idea_id,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
    )


class ContentCalendarService:
    """Owner-scoped Content Calendar business logic."""

    async def _verify_owned_creator(
        self,
        db: AsyncSession,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID | None,
    ) -> uuid.UUID | None:
        if creator_profile_id is None:
            return None
        stmt = select(CreatorProfile.id).where(
            CreatorProfile.id == creator_profile_id,
            CreatorProfile.owner_user_id == owner_user_id,
        )
        found = (await db.execute(stmt)).scalar_one_or_none()
        if found is None:
            raise AppException(
                code="CREATOR_PROFILE_NOT_FOUND",
                message="Creator profile not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return found

    async def list_entries(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        status: str | None = None,
        content_type: str | None = None,
    ) -> CalendarEntryListResponse:
        repo = ContentCalendarRepository(db)
        all_entries = await repo.list_entries(
            owner_user_id,
            creator_profile_id=creator_profile_id,
        )
        filtered = await repo.list_entries(
            owner_user_id,
            creator_profile_id=creator_profile_id,
            start_date=start_date,
            end_date=end_date,
            status=status,
            content_type=content_type,
        )
        counts = CalendarCounts(
            total=len(all_entries),
            draft=sum(1 for e in all_entries if e.status == "draft"),
            planned=sum(1 for e in all_entries if e.status == "planned"),
            scheduled=sum(1 for e in all_entries if e.status == "scheduled"),
            published=sum(1 for e in all_entries if e.status == "published"),
        )
        return CalendarEntryListResponse(
            items=[_to_response(item) for item in filtered],
            counts=counts,
        )

    async def create_entry(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: CalendarEntryCreate,
    ) -> CalendarEntryResponse:
        await self._verify_owned_creator(
            db, owner_user_id, payload.creator_profile_id
        )
        entry = ContentCalendarEntry(
            owner_user_id=owner_user_id,
            creator_profile_id=payload.creator_profile_id,
            title=payload.title.strip(),
            content_type=payload.content_type,
            status=payload.status,
            scheduled_date=payload.scheduled_date,
            scheduled_time=payload.scheduled_time,
            caption_notes=payload.caption_notes,
            hashtags_json=[tag.strip() for tag in payload.hashtags if tag.strip()],
            source_idea_id=payload.source_idea_id,
        )
        created = await ContentCalendarRepository(db).create_entry(entry)
        return _to_response(created)

    async def update_entry(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        entry_id: uuid.UUID,
        payload: CalendarEntryUpdate,
    ) -> CalendarEntryResponse:
        repo = ContentCalendarRepository(db)
        entry = await repo.get_by_id(owner_user_id, entry_id)
        if entry is None:
            raise AppException(
                code="CALENDAR_ENTRY_NOT_FOUND",
                message="Calendar entry not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        if payload.creator_profile_id is not None:
            await self._verify_owned_creator(
                db, owner_user_id, payload.creator_profile_id
            )
            entry.creator_profile_id = payload.creator_profile_id
        if payload.title is not None:
            entry.title = payload.title.strip()
        if payload.content_type is not None:
            entry.content_type = payload.content_type
        if payload.status is not None:
            entry.status = payload.status
        if payload.scheduled_date is not None:
            entry.scheduled_date = payload.scheduled_date
        if payload.scheduled_time is not None:
            entry.scheduled_time = payload.scheduled_time
        if payload.caption_notes is not None:
            entry.caption_notes = payload.caption_notes
        if payload.hashtags is not None:
            entry.hashtags_json = [
                tag.strip() for tag in payload.hashtags if tag.strip()
            ]

        await db.flush()
        await db.refresh(entry)
        return _to_response(entry)

    async def delete_entry(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        entry_id: uuid.UUID,
    ) -> None:
        repo = ContentCalendarRepository(db)
        entry = await repo.get_by_id(owner_user_id, entry_id)
        if entry is None:
            raise AppException(
                code="CALENDAR_ENTRY_NOT_FOUND",
                message="Calendar entry not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        await repo.delete_entry(entry)

    async def import_ideas(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: CalendarImportIdeasRequest,
    ) -> CalendarImportIdeasResponse:
        await self._verify_owned_creator(
            db, owner_user_id, payload.creator_profile_id
        )
        stmt = select(GeneratedContentIdea).where(
            GeneratedContentIdea.owner_user_id == owner_user_id
        )
        if payload.creator_profile_id is not None:
            stmt = stmt.where(
                GeneratedContentIdea.creator_profile_id == payload.creator_profile_id
            )
        stmt = stmt.order_by(GeneratedContentIdea.created_at.desc()).limit(
            payload.limit
        )
        ideas = list((await db.execute(stmt)).scalars().all())

        repo = ContentCalendarRepository(db)
        existing = await repo.list_entries(owner_user_id)
        existing_idea_ids = {
            e.source_idea_id for e in existing if e.source_idea_id is not None
        }

        base_date = payload.start_date or date.today()
        imported: list[CalendarEntryResponse] = []
        offset = 0
        for idea in ideas:
            if idea.id in existing_idea_ids:
                continue
            fmt = idea.format_type if idea.format_type in {"REEL", "CAROUSEL", "POST"} else "REEL"
            entry = ContentCalendarEntry(
                owner_user_id=owner_user_id,
                creator_profile_id=idea.creator_profile_id,
                title=idea.title[:200],
                content_type=fmt,
                status="planned",
                scheduled_date=base_date + timedelta(days=offset * 2),
                caption_notes=idea.caption_draft,
                hashtags_json=[],
                source_idea_id=idea.id,
            )
            created = await repo.create_entry(entry)
            imported.append(_to_response(created))
            offset += 1

        return CalendarImportIdeasResponse(
            imported_count=len(imported),
            items=imported,
        )
