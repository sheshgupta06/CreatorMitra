"""Pydantic v2 schemas for AudienceInsights retrieval and availability states."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import PaginationMeta, ProvenanceMetadata

BreakdownType = Literal["age_gender", "country", "city", "online_followers", "locale"]
AvailabilityStatus = Literal[
    "available",
    "insufficient_followers",
    "permission_missing",
    "unavailable",
]


class AudienceInsightItem(BaseModel):
    """Normalized audience demographic breakdown preserving availability_status faithfully."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    creator_profile_id: uuid.UUID
    social_account_id: uuid.UUID | None = None
    metric_name: str
    breakdown_type: BreakdownType
    breakdown_json: dict[str, Any] = Field(default_factory=dict)
    availability_status: AvailabilityStatus
    period: str
    provenance: ProvenanceMetadata
    created_at: datetime
    updated_at: datetime


class AudienceInsightsListResponse(BaseModel):
    """Paginated response returned by GET /api/v1/creators/{creator_id}/audience-insights."""

    model_config = ConfigDict(extra="forbid")

    creator_profile_id: uuid.UUID
    source_type: str
    items: list[AudienceInsightItem]
    pagination: PaginationMeta
