"""Strict Pydantic v2 schemas and provenance contracts for Data Collection Engine."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import PaginationMeta

ProvenanceSource = Literal["user_upload", "synthetic_demo", "instagram_api"]
DbSourceType = Literal[
    "meta_api",
    "user_upload",
    "synthetic_demo",
    "public_dataset",
    "paid_provider",
]
MediaType = Literal["IMAGE", "VIDEO", "CAROUSEL_ALBUM"]
MediaProductType = Literal["FEED", "REELS", "STORY"]

PROVENANCE_TO_DB_SOURCE_TYPE: dict[ProvenanceSource, DbSourceType] = {
    "user_upload": "user_upload",
    "synthetic_demo": "synthetic_demo",
    "instagram_api": "meta_api",
}


def map_domain_provenance_to_db_source_type(source_type: ProvenanceSource) -> DbSourceType:
    """Map domain provenance label safely to existing DB `data_sources.source_type` enum."""
    return PROVENANCE_TO_DB_SOURCE_TYPE[source_type]


class DataQualityIssue(BaseModel):
    """Sanitized row or schema quality diagnostic entry (never stores raw secrets or PII)."""

    model_config = ConfigDict(extra="forbid")

    row_number: int | None = Field(default=None, ge=1)
    field: str | None = Field(default=None, max_length=64)
    code: str = Field(max_length=64)
    message: str = Field(max_length=255)
    severity: Literal["warning", "error"]


class NormalizedMetrics(BaseModel):
    """Nullable content metrics preserving strict missing-data semantics (no estimation)."""

    model_config = ConfigDict(extra="forbid")

    views: int | None = Field(default=None, ge=0)
    reach: int | None = Field(default=None, ge=0)
    likes: int | None = Field(default=None, ge=0)
    comments: int | None = Field(default=None, ge=0)
    shares: int | None = Field(default=None, ge=0)
    saves: int | None = Field(default=None, ge=0)
    total_interactions: int | None = Field(default=None, ge=0)
    engagement_rate_by_reach: float | None = Field(default=None, ge=0.0)
    save_rate: float | None = Field(default=None, ge=0.0)
    availability_notes: dict[str, str] = Field(default_factory=dict)


class NormalizedMediaRecord(BaseModel):
    """Canonical normalized media post or Reel record."""

    model_config = ConfigDict(extra="forbid")

    external_media_id: str | None = Field(default=None, max_length=128)
    shortcode: str | None = Field(default=None, max_length=64)
    media_type: MediaType
    media_product_type: MediaProductType | None = None
    caption: str | None = Field(default=None, max_length=5000)
    hashtags: list[str] = Field(default_factory=list)
    permalink: str | None = Field(default=None, max_length=512)
    video_duration_seconds: float | None = Field(default=None, ge=0.0, le=36000.0)
    published_at: datetime
    source_type: ProvenanceSource
    dedup_key: str = Field(max_length=128)
    metrics: NormalizedMetrics


class NormalizedCreatorProfile(BaseModel):
    """Canonical normalized creator profile snapshot."""

    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=128)
    display_name: str | None = Field(default=None, max_length=255)
    bio: str | None = Field(default=None, max_length=1000)
    followers_count: int | None = Field(default=None, ge=0)
    following_count: int | None = Field(default=None, ge=0)
    media_count: int | None = Field(default=None, ge=0)
    source_type: ProvenanceSource
    collected_at: datetime


class DataQualityReport(BaseModel):
    """Aggregated validation, deduplication, and completeness assessment for an import batch."""

    model_config = ConfigDict(extra="forbid")

    rows_total: int = Field(ge=0)
    rows_accepted: int = Field(ge=0)
    rows_rejected: int = Field(ge=0)
    duplicate_rows_skipped: int = Field(ge=0)
    completeness_score: float = Field(ge=0.0, le=1.0)
    missing_metrics_columns: list[str] = Field(default_factory=list)
    has_private_insights: bool = False
    warnings: list[DataQualityIssue] = Field(default_factory=list)
    errors: list[DataQualityIssue] = Field(default_factory=list)


class IngestionBatchResult(BaseModel):
    """Complete internal result returned by normalization and quality validation."""

    model_config = ConfigDict(extra="forbid")

    source_type: ProvenanceSource
    profile: NormalizedCreatorProfile | None = None
    records: list[NormalizedMediaRecord] = Field(default_factory=list)
    quality: DataQualityReport


class ImportJobSummary(BaseModel):
    """Serialized owner-scoped import job record (no internal sensitive fields)."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    data_source_id: uuid.UUID
    file_format: Literal["csv", "json", "api_sync"]
    status: Literal["queued", "processing", "completed", "failed"]
    rows_total: int = Field(ge=0)
    rows_accepted: int = Field(ge=0)
    rows_rejected: int = Field(ge=0)
    error_summary_json: dict[str, Any] | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class IngestionUploadResponse(BaseModel):
    """Response returned by POST /api/v1/uploads/import."""

    model_config = ConfigDict(extra="forbid")

    job: ImportJobSummary
    provenance: ProvenanceSource
    db_source_type: DbSourceType
    is_synthetic: bool = False
    quality: DataQualityReport
    profile: NormalizedCreatorProfile | None = None
    records_preview: list[NormalizedMediaRecord] = Field(default_factory=list)


class ImportJobListResponse(BaseModel):
    """Paginated list of owner-scoped data import jobs."""

    model_config = ConfigDict(extra="forbid")

    items: list[ImportJobSummary]
    pagination: PaginationMeta


class SyntheticDemoDatasetResponse(BaseModel):
    """Explicitly isolated synthetic demo dataset response."""

    model_config = ConfigDict(extra="forbid")

    source_type: Literal["synthetic_demo"] = "synthetic_demo"
    is_synthetic: Literal[True] = True
    license_reference: str
    notice: str
    profile: NormalizedCreatorProfile
    media: list[NormalizedMediaRecord]
    quality: DataQualityReport


class VerifiedDataSourceSummary(BaseModel):
    """Registered verified data source entry visible to authenticated tenants via RLS."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    name: str
    source_type: DbSourceType
    license_reference: str
    audit_status: Literal["verified"]


class SourceCapabilitySummary(BaseModel):
    """Runtime availability status of each CreatorMitra ingestion adapter."""

    model_config = ConfigDict(extra="forbid")

    provenance: ProvenanceSource
    db_source_type: DbSourceType
    enabled: bool
    reason: str | None = None


class DataSourcesResponse(BaseModel):
    """Verified data sources and connector readiness summary."""

    model_config = ConfigDict(extra="forbid")

    capabilities: list[SourceCapabilitySummary]
    verified_sources: list[VerifiedDataSourceSummary]


class JsonUploadEnvelope(BaseModel):
    """Structured JSON upload wrapper accepted cleanly alongside multipart/raw uploads."""

    model_config = ConfigDict(extra="forbid")

    filename: str = Field(min_length=1, max_length=255)
    file_format: Literal["csv", "json"]
    content: str | dict[str, Any] | list[dict[str, Any]]
    data_source_id: uuid.UUID | None = None
