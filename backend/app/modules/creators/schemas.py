"""Pydantic v2 schemas for CreatorProfile, ContentCategory, and CreatorCategory."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import PaginationMeta, ProvenanceMetadata, ProvenanceSource

AccountType = Literal["creator", "business", "personal", "unknown"]


class ContentCategoryResponse(BaseModel):
    """Normalized content niche category definition."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    slug: str
    name: str
    parent_category_id: uuid.UUID | None = None
    description: str | None = None
    is_active: bool


class ContentCategoryListResponse(BaseModel):
    """List of active creator content categories."""

    model_config = ConfigDict(extra="forbid")

    items: list[ContentCategoryResponse]


class CreatorCategoryAssignmentRequest(BaseModel):
    """Requested category assignment on the authenticated creator's profile."""

    model_config = ConfigDict(extra="forbid")

    category_id: uuid.UUID
    is_primary: bool = False
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)


class CreatorCategoryResponse(BaseModel):
    """Assigned category entry with provenance."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    category_id: uuid.UUID
    slug: str
    name: str
    is_primary: bool
    confidence_score: float | None = None
    provenance: ProvenanceMetadata


class CreatorProfileSummary(BaseModel):
    """Creator profile snapshot preserving NULL values for unavailable counts."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    social_account_id: uuid.UUID | None = None
    import_job_id: uuid.UUID | None = None
    username: str
    display_name: str | None = None
    bio: str | None = None
    profile_picture_url: str | None = None
    account_type: AccountType | None = None
    followers_count: int | None = None
    following_count: int | None = None
    media_count: int | None = None
    detected_niche: str | None = None
    detected_category: str | None = None
    provenance: ProvenanceMetadata
    created_at: datetime
    updated_at: datetime


class CreatorProfileDetailResponse(CreatorProfileSummary):
    """Creator profile response including assigned normalized categories."""

    categories: list[CreatorCategoryResponse] = Field(default_factory=list)


class CreatorProfileListResponse(BaseModel):
    """Paginated list of owner-scoped creator profiles."""

    model_config = ConfigDict(extra="forbid")

    items: list[CreatorProfileSummary]
    pagination: PaginationMeta


class CreatorProfileUpdateRequest(BaseModel):
    """Strict self-update payload for editable profile attributes (provenance is immutable)."""

    model_config = ConfigDict(extra="forbid")

    creator_id: uuid.UUID | None = None
    source_type: ProvenanceSource | None = None
    display_name: str | None = Field(default=None, max_length=255)
    bio: str | None = Field(default=None, max_length=2000)
    account_type: AccountType | None = None
    detected_niche: str | None = Field(default=None, max_length=128)
    detected_category: str | None = Field(default=None, max_length=128)
    category_assignments: list[CreatorCategoryAssignmentRequest] | None = Field(
        default=None, max_length=10
    )

    @model_validator(mode="after")
    def validate_assignments(self) -> "CreatorProfileUpdateRequest":
        """Reject duplicate categories or multiple primary category flags."""
        if self.category_assignments is not None:
            seen_ids: set[uuid.UUID] = set()
            primary_count = 0
            for item in self.category_assignments:
                if item.category_id in seen_ids:
                    raise ValueError("Duplicate category_id in category_assignments.")
                seen_ids.add(item.category_id)
                if item.is_primary:
                    primary_count += 1
            if primary_count > 1:
                raise ValueError("At most one category assignment can have is_primary=true.")
        return self
