"""Pydantic v2 schemas for CreatorMedia and nullable MediaMetrics retrieval."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import PaginationMeta, ProvenanceMetadata

MediaType = Literal["IMAGE", "VIDEO", "CAROUSEL_ALBUM"]
MediaProductType = Literal["FEED", "REELS", "STORY", "AD"]


class MediaMetricsResponse(BaseModel):
    """Normalized media metrics preserving NULL for missing/unavailable fields (never zero)."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    media_id: uuid.UUID
    views: int | None = None
    reach: int | None = None
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None
    saves: int | None = None
    total_interactions: int | None = None
    engagement_rate_by_reach: float | None = None
    save_rate: float | None = None
    availability_notes: dict[str, Any] = Field(default_factory=dict)
    provenance: ProvenanceMetadata
    created_at: datetime
    updated_at: datetime


class CreatorMediaItem(BaseModel):
    """Normalized post or Reel with provenance and optional attached latest metrics."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    creator_profile_id: uuid.UUID
    import_job_id: uuid.UUID | None = None
    external_media_id: str | None = None
    shortcode: str | None = None
    dedup_key: str
    media_type: MediaType
    media_product_type: MediaProductType | None = None
    caption: str | None = None
    hashtags: list[str] = Field(default_factory=list)
    permalink: str | None = None
    video_duration_seconds: float | None = None
    published_at: datetime
    metrics: MediaMetricsResponse | None = None
    provenance: ProvenanceMetadata
    created_at: datetime
    updated_at: datetime


class CreatorMediaListResponse(BaseModel):
    """Paginated list of creator media posts and Reels."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    source_type: str
    items: list[CreatorMediaItem]
    pagination: PaginationMeta


class MediaMetricsDetailResponse(BaseModel):
    """Response returned by GET /api/v1/media/{media_id}/metrics."""

    model_config = ConfigDict(extra="forbid")

    media_id: uuid.UUID
    creator_profile_id: uuid.UUID
    external_media_id: str | None = None
    media_type: MediaType
    media_product_type: MediaProductType | None = None
    published_at: datetime
    metrics: MediaMetricsResponse
