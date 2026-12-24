"""Common API response schemas and shared pagination/provenance helpers."""

import math
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ProvenanceSource = Literal[
    "user_upload",
    "synthetic_demo",
    "instagram_api",
    "public_research",
]


class ProvenanceMetadata(BaseModel):
    """Canonical data provenance contract preserved on every Creator Data Foundation record."""

    model_config = ConfigDict(extra="forbid")

    source_type: ProvenanceSource
    source_id: uuid.UUID
    external_source_ref: str | None = None
    collected_at: datetime
    license_reference: str
    data_freshness: str
    is_synthetic: bool = False
    is_public_research: bool = False


def build_provenance_metadata(
    *,
    source_type: str,
    source_id: uuid.UUID,
    external_source_ref: str | None,
    collected_at: datetime,
    license_reference: str,
    data_freshness: str,
) -> ProvenanceMetadata:
    """Build explicit provenance payload flagging synthetic and public-research origin clearly."""
    return ProvenanceMetadata(
        source_type=source_type,  # type: ignore[arg-type]
        source_id=source_id,
        external_source_ref=external_source_ref,
        collected_at=collected_at,
        license_reference=license_reference,
        data_freshness=data_freshness,
        is_synthetic=source_type == "synthetic_demo",
        is_public_research=source_type == "public_research",
    )


class ErrorDetail(BaseModel):
    """Structured error body matching API_SPEC.md."""

    code: str
    message: str
    request_id: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorEnvelope(BaseModel):
    """Top-level error response wrapper."""

    error: ErrorDetail


class PaginationMeta(BaseModel):
    """Standard pagination metadata."""

    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total_items: int = Field(ge=0)
    total_pages: int = Field(ge=0)


def build_pagination_meta(*, page: int, page_size: int, total_items: int) -> PaginationMeta:
    """Compute standardized pagination metadata for list endpoints."""
    total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
    return PaginationMeta(
        page=page,
        page_size=page_size,
        total_items=total_items,
        total_pages=total_pages,
    )


class PaginatedResponse[T](BaseModel):
    """Generic paginated list response."""

    items: list[T]
    pagination: PaginationMeta


class HealthResponse(BaseModel):
    """Liveness probe response."""

    status: Literal["ok"]
    service: str
    environment: str


class ReadinessChecks(BaseModel):
    """Dependency readiness statuses."""

    database: Literal["ok", "unavailable"]
    redis: Literal["ok", "unavailable"]


class ReadinessResponse(BaseModel):
    """Readiness probe response."""

    status: Literal["ready", "degraded"]
    checks: ReadinessChecks
