"""Authenticated API v1 router for AudienceInsights endpoints."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import AuthenticatedPrincipal, get_active_principal_and_db
from app.modules.audience.schemas import AudienceInsightsListResponse, BreakdownType
from app.modules.audience.service import AudienceService
from app.schemas.common import ProvenanceSource

router = APIRouter(tags=["audience"])


@router.get(
    "/creators/{creator_id}/audience-insights",
    response_model=AudienceInsightsListResponse,
    summary="Retrieve paginated audience insights for an owned CreatorProfile",
)
async def get_creator_audience_insights(
    creator_id: uuid.UUID,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    breakdown_type: Annotated[BreakdownType | None, Query()] = None,
    metric_name: Annotated[str | None, Query(max_length=64)] = None,
    period: Annotated[str | None, Query(max_length=32)] = None,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> AudienceInsightsListResponse:
    """Return owner-verified demographic insights preserving availability_status."""
    principal, db = auth_ctx
    return await AudienceService().list_audience_insights(
        db,
        owner_user_id=principal.user_id,
        creator_id=creator_id,
        page=page,
        page_size=page_size,
        breakdown_type=breakdown_type,
        metric_name=metric_name,
        period=period,
        source_type=source_type,
    )
