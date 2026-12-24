"""Authenticated API v1 router for Creator PerformanceHistory endpoints."""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import AuthenticatedPrincipal, get_active_principal_and_db
from app.modules.analytics.schemas import PerformanceHistoryResponse
from app.modules.analytics.service import AnalyticsService
from app.schemas.common import ProvenanceSource

router = APIRouter(tags=["analytics"])


@router.get(
    "/creators/{creator_id}/performance",
    response_model=PerformanceHistoryResponse,
    summary="Retrieve paginated performance history for an owned CreatorProfile",
)
async def get_creator_performance_history(
    creator_id: uuid.UUID,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 30,
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
    media_id: Annotated[uuid.UUID | None, Query()] = None,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> PerformanceHistoryResponse:
    """Return owner-verified time-series performance metrics with NULL preservation."""
    principal, db = auth_ctx
    return await AnalyticsService().get_creator_performance(
        db,
        owner_user_id=principal.user_id,
        creator_id=creator_id,
        page=page,
        page_size=page_size,
        start_date=start_date,
        end_date=end_date,
        media_id=media_id,
        source_type=source_type,
    )
