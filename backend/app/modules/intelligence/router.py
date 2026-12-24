"""Authenticated API v1 router exposing the 7 Creator Intelligence Engine endpoints."""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    AuthenticatedPrincipal,
    get_active_principal_and_db,
    verify_csrf_request,
)
from app.modules.intelligence.content_analyzer import analyze_content_item
from app.modules.intelligence.schemas import (
    ContentAnalyzeRequest,
    ContentAnalyzeResponse,
    ContentCategoriesResponse,
    ContentPerformanceResponse,
    CreatorScoreResponse,
    EngagementAnalysisResponse,
    GrowthAnalysisResponse,
    IntelligenceOverviewResponse,
    PostingPatternsResponse,
)
from app.modules.intelligence.service import IntelligenceService
from app.schemas.common import ProvenanceSource

router = APIRouter(prefix="/intelligence", tags=["intelligence"])


@router.get(
    "/overview",
    response_model=IntelligenceOverviewResponse,
    summary="Unified Creator Intelligence overview",
)
async def get_intelligence_overview(
    creator_id: Annotated[uuid.UUID | None, Query()] = None,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> IntelligenceOverviewResponse:
    """Return complete intelligence overview for the authenticated owner's profile."""
    principal, db = auth_ctx
    return await IntelligenceService().get_overview(
        db,
        owner_user_id=principal.user_id,
        creator_id=creator_id,
        source_type=source_type,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/engagement",
    response_model=EngagementAnalysisResponse,
    summary="Analyze creator engagement by followers, reach, Posts, and Reels",
)
async def get_intelligence_engagement(
    creator_id: Annotated[uuid.UUID | None, Query()] = None,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> EngagementAnalysisResponse:
    """Return explainable engagement metrics preserving NULL for unavailable fields."""
    principal, db = auth_ctx
    return await IntelligenceService().get_engagement(
        db,
        owner_user_id=principal.user_id,
        creator_id=creator_id,
        source_type=source_type,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/content-performance",
    response_model=ContentPerformanceResponse,
    summary="Analyze best posts, best Reels, underperforming items, and format splits",
)
async def get_intelligence_content_performance(
    creator_id: Annotated[uuid.UUID | None, Query()] = None,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> ContentPerformanceResponse:
    """Return paginated content performance rankings and quartile distributions."""
    principal, db = auth_ctx
    return await IntelligenceService().get_content_performance(
        db,
        owner_user_id=principal.user_id,
        creator_id=creator_id,
        source_type=source_type,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/growth",
    response_model=GrowthAnalysisResponse,
    summary="Analyze historical follower changes, cadence trends, and engagement trajectory",
)
async def get_intelligence_growth(
    creator_id: Annotated[uuid.UUID | None, Query()] = None,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 30,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> GrowthAnalysisResponse:
    """Return creator growth analysis without inventing historical follower counts."""
    principal, db = auth_ctx
    return await IntelligenceService().get_growth(
        db,
        owner_user_id=principal.user_id,
        creator_id=creator_id,
        source_type=source_type,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/content-categories",
    response_model=ContentCategoriesResponse,
    summary="Analyze dominant niches, category engagement, and niche concentration",
)
async def get_intelligence_content_categories(
    creator_id: Annotated[uuid.UUID | None, Query()] = None,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> ContentCategoriesResponse:
    """Return deterministic rule-based category breakdown and concentration scores."""
    principal, db = auth_ctx
    return await IntelligenceService().get_content_categories(
        db,
        owner_user_id=principal.user_id,
        creator_id=creator_id,
        source_type=source_type,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/posting-patterns",
    response_model=PostingPatternsResponse,
    summary="Analyze posting frequency, day-wise and UTC hour-wise patterns",
)
async def get_intelligence_posting_patterns(
    creator_id: Annotated[uuid.UUID | None, Query()] = None,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> PostingPatternsResponse:
    """Return posting cadence patterns with strict best-time sample/timestamp guards."""
    principal, db = auth_ctx
    return await IntelligenceService().get_posting_patterns(
        db,
        owner_user_id=principal.user_id,
        creator_id=creator_id,
        source_type=source_type,
        start_date=start_date,
        end_date=end_date,
    )


@router.get(
    "/creator-score",
    response_model=CreatorScoreResponse,
    summary="Compute explainable weighted Creator Intelligence Score",
)
async def get_intelligence_creator_score(
    creator_id: Annotated[uuid.UUID | None, Query()] = None,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> CreatorScoreResponse:
    """Return weighted heuristic score with transparent coverage and official-metric disclaimer."""
    principal, db = auth_ctx
    return await IntelligenceService().get_creator_score(
        db,
        owner_user_id=principal.user_id,
        creator_id=creator_id,
        source_type=source_type,
        start_date=start_date,
        end_date=end_date,
    )


@router.post(
    "/analyze-content",
    response_model=ContentAnalyzeResponse,
    summary="Analyze synced media or submitted caption/URL using real signals",
)
async def analyze_content(
    payload: ContentAnalyzeRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> ContentAnalyzeResponse:
    """Analyze caption, hashtags, and stored metrics without fabricating unavailable numbers."""
    principal, db = auth_ctx
    return await analyze_content_item(
        db,
        owner_user_id=principal.user_id,
        payload=payload,
    )
