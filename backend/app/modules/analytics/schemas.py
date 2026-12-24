"""Pydantic v2 schemas for time-series PerformanceHistory retrieval."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.common import PaginationMeta, ProvenanceMetadata


class PerformanceSnapshotItem(BaseModel):
    """Point-in-time performance snapshot preserving NULL for unavailable metrics."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    creator_profile_id: uuid.UUID
    media_id: uuid.UUID | None = None
    snapshot_date: date
    followers_count: int | None = None
    views: int | None = None
    reach: int | None = None
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None
    saves: int | None = None
    total_interactions: int | None = None
    engagement_rate_by_reach: float | None = None
    provenance: ProvenanceMetadata
    created_at: datetime
    updated_at: datetime


class PerformanceSummaryMetrics(BaseModel):
    """Non-fabricated aggregate metrics across the filtered performance window (NULL if missing)."""

    model_config = ConfigDict(extra="forbid")

    snapshots_count: int
    total_views: int | None = None
    total_reach: int | None = None
    total_likes: int | None = None
    total_comments: int | None = None
    total_shares: int | None = None
    total_saves: int | None = None
    avg_engagement_rate_by_reach: float | None = None


class PerformanceHistoryResponse(BaseModel):
    """Paginated response returned by GET /api/v1/creators/{creator_id}/performance."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    source_type: str
    summary: PerformanceSummaryMetrics
    items: list[PerformanceSnapshotItem]
    pagination: PaginationMeta
