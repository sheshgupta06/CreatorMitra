"""Authenticated API v1 router for Content Calendar."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    AuthenticatedPrincipal,
    get_active_principal_and_db,
    verify_csrf_request,
)
from app.modules.content_calendar.schemas import (
    CalendarContentType,
    CalendarEntryCreate,
    CalendarEntryListResponse,
    CalendarEntryResponse,
    CalendarEntryUpdate,
    CalendarImportIdeasRequest,
    CalendarImportIdeasResponse,
    CalendarStatus,
)
from app.modules.content_calendar.service import ContentCalendarService

router = APIRouter(prefix="/calendar", tags=["content-calendar"])


@router.get(
    "/entries",
    response_model=CalendarEntryListResponse,
    summary="List Content Calendar entries for the authenticated user",
)
async def list_calendar_entries(
    creator_profile_id: Annotated[uuid.UUID | None, Query()] = None,
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
    entry_status: Annotated[CalendarStatus | None, Query(alias="status")] = None,
    content_type: Annotated[CalendarContentType | None, Query()] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> CalendarEntryListResponse:
    principal, db = auth_ctx
    return await ContentCalendarService().list_entries(
        db,
        owner_user_id=principal.user_id,
        creator_profile_id=creator_profile_id,
        start_date=start_date,
        end_date=end_date,
        status=entry_status,
        content_type=content_type,
    )


@router.post(
    "/entries",
    response_model=CalendarEntryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new Content Calendar entry",
)
async def create_calendar_entry(
    payload: CalendarEntryCreate,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> CalendarEntryResponse:
    principal, db = auth_ctx
    created = await ContentCalendarService().create_entry(
        db, owner_user_id=principal.user_id, payload=payload
    )
    await db.commit()
    return created


@router.patch(
    "/entries/{entry_id}",
    response_model=CalendarEntryResponse,
    summary="Update or reschedule a Content Calendar entry",
)
async def update_calendar_entry(
    entry_id: uuid.UUID,
    payload: CalendarEntryUpdate,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> CalendarEntryResponse:
    principal, db = auth_ctx
    updated = await ContentCalendarService().update_entry(
        db, owner_user_id=principal.user_id, entry_id=entry_id, payload=payload
    )
    await db.commit()
    return updated


@router.delete(
    "/entries/{entry_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a Content Calendar entry",
)
async def delete_calendar_entry(
    entry_id: uuid.UUID,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> Response:
    principal, db = auth_ctx
    await ContentCalendarService().delete_entry(
        db, owner_user_id=principal.user_id, entry_id=entry_id
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/import-ideas",
    response_model=CalendarImportIdeasResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Import saved AI content ideas into the Content Calendar",
)
async def import_calendar_ideas(
    payload: CalendarImportIdeasRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> CalendarImportIdeasResponse:
    principal, db = auth_ctx
    result = await ContentCalendarService().import_ideas(
        db, owner_user_id=principal.user_id, payload=payload
    )
    await db.commit()
    return result
