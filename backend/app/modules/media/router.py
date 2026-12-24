"""Authenticated API v1 router for CreatorMedia and MediaMetrics endpoints."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import AuthenticatedPrincipal, get_active_principal_and_db
from app.modules.media.schemas import (
    CreatorMediaListResponse,
    MediaMetricsDetailResponse,
    MediaProductType,
    MediaType,
)
from app.modules.media.service import MediaService
from app.schemas.common import ProvenanceSource

router = APIRouter(tags=["media"])


@router.get(
    "/creators/{creator_id}/media",
    response_model=CreatorMediaListResponse,
    summary="List paginated media items for an owned CreatorProfile",
)
async def list_creator_media(
    creator_id: uuid.UUID,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    media_type: Annotated[MediaType | None, Query()] = None,
    media_product_type: Annotated[MediaProductType | None, Query()] = None,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    published_after: Annotated[datetime | None, Query()] = None,
    published_before: Annotated[datetime | None, Query()] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> CreatorMediaListResponse:
    """Return owner-verified media posts & Reels preserving NULL metrics."""
    principal, db = auth_ctx
    return await MediaService().list_creator_media(
        db,
        owner_user_id=principal.user_id,
        creator_id=creator_id,
        page=page,
        page_size=page_size,
        media_type=media_type,
        media_product_type=media_product_type,
        source_type=source_type,
        published_after=published_after,
        published_before=published_before,
    )


@router.get(
    "/media/{media_id}/metrics",
    response_model=MediaMetricsDetailResponse,
    summary="Retrieve normalized metrics for an owned media item",
)
async def get_media_metrics(
    media_id: uuid.UUID,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> MediaMetricsDetailResponse:
    """Return nullable MediaMetrics strictly scoped to authenticated tenant."""
    principal, db = auth_ctx
    return await MediaService().get_media_metrics(
        db,
        owner_user_id=principal.user_id,
        media_id=media_id,
    )
