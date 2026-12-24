"""Authenticated API v1 router for Creator Discovery."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    AuthenticatedPrincipal,
    get_active_principal_and_db,
    verify_csrf_request,
)
from app.modules.discovery.schemas import (
    DiscoverySearchResponse,
    SavedDiscoveryCreatorResponse,
    SavedDiscoveryListResponse,
    SaveDiscoveryCreatorRequest,
)
from app.modules.discovery.service import CreatorDiscoveryService

router = APIRouter(prefix="/discovery", tags=["creator-discovery"])


@router.get(
    "/search",
    response_model=DiscoverySearchResponse,
    summary="Search real imported/saved creator profiles",
)
async def search_discovery_creators(
    q: Annotated[str | None, Query(max_length=120)] = None,
    niche: Annotated[str | None, Query(max_length=120)] = None,
    min_followers: Annotated[int | None, Query(ge=0)] = None,
    max_followers: Annotated[int | None, Query(ge=0)] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> DiscoverySearchResponse:
    principal, db = auth_ctx
    return await CreatorDiscoveryService().search_creators(
        db,
        owner_user_id=principal.user_id,
        query=q,
        niche=niche,
        min_followers=min_followers,
        max_followers=max_followers,
    )


@router.get(
    "/saved",
    response_model=SavedDiscoveryListResponse,
    summary="List saved discovery creators for the authenticated user",
)
async def list_saved_discovery_creators(
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> SavedDiscoveryListResponse:
    principal, db = auth_ctx
    return await CreatorDiscoveryService().list_saved(
        db, owner_user_id=principal.user_id
    )


@router.post(
    "/saved",
    response_model=SavedDiscoveryCreatorResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a creator profile to the user's discovery list",
)
async def save_discovery_creator(
    payload: SaveDiscoveryCreatorRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> SavedDiscoveryCreatorResponse:
    principal, db = auth_ctx
    saved = await CreatorDiscoveryService().save_creator(
        db, owner_user_id=principal.user_id, payload=payload
    )
    await db.commit()
    return saved


@router.delete(
    "/saved/{saved_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a creator from the user's discovery list",
)
async def delete_saved_discovery_creator(
    saved_id: uuid.UUID,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> Response:
    principal, db = auth_ctx
    await CreatorDiscoveryService().delete_saved(
        db, owner_user_id=principal.user_id, saved_id=saved_id
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
