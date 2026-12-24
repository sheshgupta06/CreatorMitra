"""Authenticated API v1 router exposing the 9 AI Growth Strategy Engine endpoints."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.security import (
    AuthenticatedPrincipal,
    get_active_principal_and_db,
    verify_csrf_request,
)
from app.modules.growth_strategy.schemas import (
    ActionPlanBundleResponse,
    ActionPlanTaskResponse,
    ContentIdeaFormat,
    ContentIdeasListResponse,
    GenerateContentIdeasRequest,
    GenerateGrowthStrategyRequest,
    GrowthRecommendationResponse,
    GrowthStrategyResponse,
    PlanHorizon,
    PriorityLevel,
    RecommendationCategory,
    RecommendationFeedbackRequest,
    RecommendationsListResponse,
    UpdateTaskStatusRequest,
)
from app.modules.growth_strategy.service import GrowthStrategyService
from app.schemas.common import ProvenanceSource

router = APIRouter(prefix="/growth-strategy", tags=["growth-strategy"])


def get_growth_strategy_service(
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> GrowthStrategyService:
    """Provide GrowthStrategyService configured with active application settings."""
    return GrowthStrategyService(settings=settings)


@router.post(
    "/generate",
    response_model=GrowthStrategyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate and persist a versioned AI growth strategy",
)
async def generate_growth_strategy(
    payload: GenerateGrowthStrategyRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: GrowthStrategyService = Depends(get_growth_strategy_service),  # noqa: B008
) -> GrowthStrategyResponse:
    """Synthesize recommendations, content ideas, and action plans under RLS ownership."""
    principal, db = auth_ctx
    result = await service.generate_strategy(
        db,
        owner_user_id=principal.user_id,
        payload=payload,
    )
    await db.commit()
    return result


@router.get(
    "",
    response_model=GrowthStrategyResponse,
    summary="Retrieve the latest active AI growth strategy",
)
async def get_latest_growth_strategy(
    creator_id: Annotated[uuid.UUID | None, Query()] = None,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: GrowthStrategyService = Depends(get_growth_strategy_service),  # noqa: B008
) -> GrowthStrategyResponse:
    """Return latest generated strategy for the owner's creator profile."""
    principal, db = auth_ctx
    return await service.get_latest_strategy(
        db,
        owner_user_id=principal.user_id,
        creator_id=creator_id,
        source_type=source_type,
    )


# Static sub-paths MUST be declared prior to /{strategy_id} to prevent UUID parsing collisions.
@router.get(
    "/recommendations",
    response_model=RecommendationsListResponse,
    summary="List prioritized growth recommendations",
)
async def list_growth_recommendations(
    strategy_id: Annotated[uuid.UUID | None, Query()] = None,
    creator_id: Annotated[uuid.UUID | None, Query()] = None,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    category: Annotated[RecommendationCategory | None, Query()] = None,
    priority: Annotated[PriorityLevel | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: GrowthStrategyService = Depends(get_growth_strategy_service),  # noqa: B008
) -> RecommendationsListResponse:
    """Return paginated, filtered recommendations from the active or specified strategy."""
    principal, db = auth_ctx
    return await service.list_recommendations(
        db,
        owner_user_id=principal.user_id,
        strategy_id=strategy_id,
        creator_id=creator_id,
        source_type=source_type,
        category=category,
        priority=priority,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/content-ideas",
    response_model=ContentIdeasListResponse,
    summary="List personalized creator content ideas",
)
async def list_content_ideas(
    creator_id: Annotated[uuid.UUID | None, Query()] = None,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    format_type: Annotated[ContentIdeaFormat | None, Query()] = None,
    content_category: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: GrowthStrategyService = Depends(get_growth_strategy_service),  # noqa: B008
) -> ContentIdeasListResponse:
    """Return paginated generated content ideas scoped to owner and creator profile."""
    principal, db = auth_ctx
    return await service.list_content_ideas(
        db,
        owner_user_id=principal.user_id,
        creator_id=creator_id,
        source_type=source_type,
        format_type=format_type,
        content_category=content_category,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/content-ideas/generate",
    response_model=ContentIdeasListResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate additional personalized content ideas",
)
async def generate_more_content_ideas(
    payload: GenerateContentIdeasRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: GrowthStrategyService = Depends(get_growth_strategy_service),  # noqa: B008
) -> ContentIdeasListResponse:
    """Generate and store fresh Reel, Carousel, or Post ideas anchored to profile metrics."""
    principal, db = auth_ctx
    result = await service.generate_more_content_ideas(
        db,
        owner_user_id=principal.user_id,
        payload=payload,
    )
    await db.commit()
    return result


@router.get(
    "/action-plan",
    response_model=ActionPlanBundleResponse,
    summary="Retrieve active 7-day and 30-day action plans",
)
async def get_growth_action_plan(
    strategy_id: Annotated[uuid.UUID | None, Query()] = None,
    creator_id: Annotated[uuid.UUID | None, Query()] = None,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    plan_horizon: Annotated[PlanHorizon | None, Query()] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: GrowthStrategyService = Depends(get_growth_strategy_service),  # noqa: B008
) -> ActionPlanBundleResponse:
    """Return persisted 7-day and 30-day action plans and tasks."""
    principal, db = auth_ctx
    return await service.get_action_plans(
        db,
        owner_user_id=principal.user_id,
        strategy_id=strategy_id,
        creator_id=creator_id,
        source_type=source_type,
        plan_horizon=plan_horizon,
    )


@router.patch(
    "/tasks/{task_id}",
    response_model=ActionPlanTaskResponse,
    summary="Update action plan task execution status",
)
async def update_action_plan_task_status(
    task_id: uuid.UUID,
    payload: UpdateTaskStatusRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: GrowthStrategyService = Depends(get_growth_strategy_service),  # noqa: B008
) -> ActionPlanTaskResponse:
    """Mark a task pending, in_progress, completed, or skipped for the authenticated owner."""
    principal, db = auth_ctx
    result = await service.update_task_status(
        db,
        owner_user_id=principal.user_id,
        task_id=task_id,
        payload=payload.status,
    )
    await db.commit()
    return result


@router.post(
    "/recommendations/{recommendation_id}/feedback",
    response_model=GrowthRecommendationResponse,
    summary="Submit feedback on a growth recommendation",
)
async def submit_recommendation_feedback(
    recommendation_id: uuid.UUID,
    payload: RecommendationFeedbackRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: GrowthStrategyService = Depends(get_growth_strategy_service),  # noqa: B008
) -> GrowthRecommendationResponse:
    """Create or update creator feedback (helpful/applied/planned/dismissed) on a recommendation."""
    principal, db = auth_ctx
    result = await service.submit_recommendation_feedback(
        db,
        owner_user_id=principal.user_id,
        recommendation_id=recommendation_id,
        payload=payload,
    )
    await db.commit()
    return result


@router.get(
    "/{strategy_id}",
    response_model=GrowthStrategyResponse,
    summary="Retrieve a specific growth strategy and optional historical version",
)
async def get_growth_strategy_by_id(
    strategy_id: uuid.UUID,
    version_number: Annotated[int | None, Query(ge=1)] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: GrowthStrategyService = Depends(get_growth_strategy_service),  # noqa: B008
) -> GrowthStrategyResponse:
    """Return specific strategy version strictly owned by authenticated caller."""
    principal, db = auth_ctx
    return await service.get_strategy_by_id(
        db,
        owner_user_id=principal.user_id,
        strategy_id=strategy_id,
        version_number=version_number,
    )
