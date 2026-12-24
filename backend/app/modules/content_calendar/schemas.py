"""Pydantic schemas for Content Calendar endpoints."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, Field

CalendarContentType = Literal["REEL", "CAROUSEL", "POST", "STORY"]
CalendarStatus = Literal["draft", "planned", "scheduled", "published"]


class CalendarEntryCreate(BaseModel):
    """Payload to create a Content Calendar entry."""

    creator_profile_id: uuid.UUID | None = None
    title: str = Field(..., min_length=1, max_length=200)
    content_type: CalendarContentType = "REEL"
    status: CalendarStatus = "planned"
    scheduled_date: date
    scheduled_time: time | None = None
    caption_notes: str | None = Field(default=None, max_length=2200)
    hashtags: list[str] = Field(default_factory=list, max_length=30)
    source_idea_id: uuid.UUID | None = None


class CalendarEntryUpdate(BaseModel):
    """Payload to update or reschedule a Content Calendar entry."""

    creator_profile_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content_type: CalendarContentType | None = None
    status: CalendarStatus | None = None
    scheduled_date: date | None = None
    scheduled_time: time | None = None
    caption_notes: str | None = Field(default=None, max_length=2200)
    hashtags: list[str] | None = Field(default=None, max_length=30)


class CalendarEntryResponse(BaseModel):
    """Serialized Content Calendar entry."""

    id: uuid.UUID
    creator_profile_id: uuid.UUID | None
    title: str
    content_type: CalendarContentType
    status: CalendarStatus
    scheduled_date: date
    scheduled_time: time | None
    caption_notes: str | None
    hashtags: list[str]
    source_idea_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class CalendarCounts(BaseModel):
    """Summary counts by status for the user's calendar."""

    total: int
    draft: int
    planned: int
    scheduled: int
    published: int


class CalendarEntryListResponse(BaseModel):
    """List response for Content Calendar entries."""

    items: list[CalendarEntryResponse]
    counts: CalendarCounts
    publishing_supported: bool = False
    publishing_notice: str = (
        "CreatorMitra manages internal planning and scheduling. Automatic Instagram "
        "publishing requires an authorized Meta publishing integration."
    )


class CalendarImportIdeasRequest(BaseModel):
    """Request to import saved AI content ideas onto the calendar."""

    creator_profile_id: uuid.UUID | None = None
    start_date: date | None = None
    limit: int = Field(default=5, ge=1, le=15)


class CalendarImportIdeasResponse(BaseModel):
    """Result of importing AI content ideas into calendar entries."""

    imported_count: int
    items: list[CalendarEntryResponse]
