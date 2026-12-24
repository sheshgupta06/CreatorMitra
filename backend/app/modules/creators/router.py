"""Authenticated API v1 router for CreatorProfile and ContentCategory endpoints."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    AuthenticatedPrincipal,
    get_active_principal_and_db,
    verify_csrf_request,
)
from app.modules.creators.schemas import (
    ContentCategoryListResponse,
    CreatorProfileDetailResponse,
    CreatorProfileListResponse,
    CreatorProfileUpdateRequest,
)
from app.modules.creators.service import CreatorService
from app.schemas.common import ProvenanceSource

router = APIRouter(tags=["creators"])


@router.get(
    "/creators/me",
    response_model=CreatorProfileDetailResponse,
    summary="Retrieve authenticated creator's primary profile",
)
async def get_my_creator_profile(
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> CreatorProfileDetailResponse:
    """Return authenticated user's CreatorProfile strictly scoped under RLS."""
    principal, db = auth_ctx
    return await CreatorService().get_my_profile(
        db,
        owner_user_id=principal.user_id,
        source_type=source_type,
    )


@router.get(
    "/creators",
    response_model=CreatorProfileListResponse,
    summary="List authenticated user's creator profiles with provenance filtering",
)
async def list_my_creator_profiles(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    source_type: Annotated[ProvenanceSource | None, Query()] = None,
    include_synthetic: Annotated[bool, Query()] = False,
    include_public_research: Annotated[bool, Query()] = False,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> CreatorProfileListResponse:
    """List owner-scoped creator profiles without silently mixing synthetic/public research."""
    principal, db = auth_ctx
    return await CreatorService().list_my_profiles(
        db,
        owner_user_id=principal.user_id,
        page=page,
        page_size=page_size,
        source_type=source_type,
        include_synthetic=include_synthetic,
        include_public_research=include_public_research,
    )


@router.get(
    "/creators/{creator_id}",
    response_model=CreatorProfileDetailResponse,
    summary="Retrieve specific creator profile owned by authenticated user",
)
async def get_creator_profile_by_id(
    creator_id: uuid.UUID,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> CreatorProfileDetailResponse:
    """Fetch `creator_id` strictly verifying server-side ownership and RLS."""
    principal, db = auth_ctx
    return await CreatorService().get_profile_by_id(
        db,
        creator_id=creator_id,
        owner_user_id=principal.user_id,
    )


@router.patch(
    "/creators/me",
    response_model=CreatorProfileDetailResponse,
    dependencies=[Depends(verify_csrf_request)],
    summary="Update authenticated creator's profile metadata and categories",
)
async def update_my_creator_profile(
    payload: CreatorProfileUpdateRequest,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> CreatorProfileDetailResponse:
    """Update editable fields and ContentCategory mappings on owner's CreatorProfile."""
    principal, db = auth_ctx
    result = await CreatorService().update_my_profile(
        db,
        owner_user_id=principal.user_id,
        payload=payload,
    )
    await db.commit()
    return result


@router.get(
    "/categories",
    response_model=ContentCategoryListResponse,
    summary="List active creator content categories",
)
async def list_content_categories(
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> ContentCategoryListResponse:
    """List active ContentCategory taxonomy items under authenticated session."""
    _, db = auth_ctx
    return await CreatorService().list_categories(db)
