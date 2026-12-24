"""Pydantic schemas for Creator Discovery endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class DiscoveryCreatorItem(BaseModel):
    """Real creator profile returned by Creator Discovery (no fictional profiles)."""

    creator_profile_id: uuid.UUID | None
    username: str
    full_name: str | None
    profile_picture_url: str | None
    followers_count: int | None
    following_count: int | None
    media_count: int | None
    niche: str | None
    category: str | None
    source_type: str
    is_saved: bool = False
    profile_url: str


class DiscoverySearchResponse(BaseModel):
    """Search response containing only real persisted or HikerAPI-fetched profiles."""

    items: list[DiscoveryCreatorItem]
    total: int
    broad_search_supported: bool = False
    limitation_notice: str = (
        "Public Instagram discovery supports searching your saved/imported profiles and "
        "exact-username lookups via HikerAPI. Broad global Instagram directory search is "
        "not available."
    )


class SaveDiscoveryCreatorRequest(BaseModel):
    """Payload to save a real creator profile to the user's discovery list."""

    creator_profile_id: uuid.UUID | None = None
    username: str = Field(..., min_length=1, max_length=64)
    full_name: str | None = Field(default=None, max_length=160)
    profile_picture_url: str | None = None
    followers_count: int | None = Field(default=None, ge=0)
    following_count: int | None = Field(default=None, ge=0)
    media_count: int | None = Field(default=None, ge=0)
    niche: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)
    source_type: str = Field(default="public_research", max_length=32)


class SavedDiscoveryCreatorResponse(BaseModel):
    """Persisted saved creator item."""

    id: uuid.UUID
    creator_profile_id: uuid.UUID | None
    username: str
    full_name: str | None
    profile_picture_url: str | None
    followers_count: int | None
    following_count: int | None
    media_count: int | None
    niche: str | None
    notes: str | None
    source_type: str
    created_at: datetime


class SavedDiscoveryListResponse(BaseModel):
    """List of saved discovery creators."""

    items: list[SavedDiscoveryCreatorResponse]
