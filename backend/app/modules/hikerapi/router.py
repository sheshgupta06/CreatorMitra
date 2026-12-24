"""Authenticated test endpoints for the optional HikerAPI provider."""

from __future__ import annotations

import hashlib
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.core.security import (
    AuthenticatedPrincipal,
    get_active_principal_and_db,
    verify_csrf_request,
)
from app.database.session import get_db
from app.modules.creators.repository import CreatorRepository
from app.modules.hikerapi.provider import HikerAPIProvider
from app.modules.hikerapi.schemas import (
    HikerAPIConnectionListResponse,
    HikerAPIDisconnectResponse,
    HikerAPIPublicProfileResponse,
    HikerAPIStatusResponse,
    HikerAPISyncContentResponse,
)
from app.modules.hikerapi.service import HikerAPIProfileStore, HikerAPIService

logger = get_logger(__name__)

router = APIRouter(prefix="/hikerapi", tags=["hikerapi-public-data"])


def get_hikerapi_service(
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> HikerAPIService:
    """Build the server-side HikerAPI provider; token never reaches frontend."""
    return HikerAPIService(HikerAPIProvider(settings))


def get_hikerapi_profile_store(
    db: AsyncSession = Depends(get_db),  # noqa: B008
) -> HikerAPIProfileStore:
    """Build the owner-scoped public-profile persistence store."""
    return HikerAPIProfileStore(CreatorRepository(db))


def _audit_user_hash(user_id: UUID) -> str:
    return hashlib.sha256(user_id.bytes).hexdigest()[:16]


@router.get(
    "/status",
    response_model=HikerAPIStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Check optional HikerAPI configuration and balance",
)
async def hikerapi_status(
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: HikerAPIService = Depends(get_hikerapi_service),  # noqa: B008
) -> HikerAPIStatusResponse:
    """Return provider status only after an authenticated explicit request."""
    principal, _db = auth_ctx
    logger.info(
        "hikerapi_status_requested",
        owner_id_hash=_audit_user_hash(principal.user_id),
    )
    return await service.get_status()


@router.get(
    "/public-profile",
    response_model=HikerAPIPublicProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Look up one public Instagram profile through HikerAPI",
)
async def hikerapi_public_profile(
    username: Annotated[
        str,
        Query(
            min_length=1,
            max_length=30,
            pattern=r"^[A-Za-z0-9](?:[A-Za-z0-9._]{0,28}[A-Za-z0-9])?$",
        ),
    ],
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: HikerAPIService = Depends(get_hikerapi_service),  # noqa: B008
    profile_store: HikerAPIProfileStore = Depends(get_hikerapi_profile_store),  # noqa: B008
) -> HikerAPIPublicProfileResponse:
    """Return selected public profile fields after authenticated explicit request."""
    principal, db = auth_ctx
    logger.info(
        "hikerapi_public_profile_requested",
        owner_id_hash=_audit_user_hash(principal.user_id),
    )
    profile = await service.lookup_public_profile(username)
    stored_profile_id, provenance = await profile_store.store(
        owner_user_id=principal.user_id,
        profile=profile,
    )
    await db.commit()
    return HikerAPIPublicProfileResponse(
        profile=profile,
        stored_profile_id=stored_profile_id,
        provenance=provenance,
    )


@router.get(
    "/connections",
    response_model=HikerAPIConnectionListResponse,
    status_code=status.HTTP_200_OK,
    summary="Restore owner-scoped public-profile connections",
)
async def list_hikerapi_connections(
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    profile_store: HikerAPIProfileStore = Depends(get_hikerapi_profile_store),  # noqa: B008
) -> HikerAPIConnectionListResponse:
    """Return PostgreSQL-authoritative public-profile connections for the active user."""
    principal, db = auth_ctx
    items = await profile_store.list_connections(owner_user_id=principal.user_id)
    await db.commit()
    return HikerAPIConnectionListResponse(items=items)


@router.delete(
    "/connections/{profile_id}",
    response_model=HikerAPIDisconnectResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_csrf_request)],
    summary="Explicitly disconnect one public Instagram profile",
)
async def disconnect_hikerapi_connection(
    profile_id: UUID,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    profile_store: HikerAPIProfileStore = Depends(get_hikerapi_profile_store),  # noqa: B008
) -> HikerAPIDisconnectResponse:
    """Remove only the connection row; historical profile and analytics remain."""
    principal, db = auth_ctx
    disconnected = await profile_store.disconnect(
        owner_user_id=principal.user_id,
        profile_id=profile_id,
    )
    if not disconnected:
        raise AppException(
            code="PUBLIC_PROFILE_CONNECTION_NOT_FOUND",
            message="The public profile connection was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    await db.commit()
    return HikerAPIDisconnectResponse(profile_id=profile_id)


@router.post(
    "/connections/{profile_id}/sync-content",
    response_model=HikerAPISyncContentResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_csrf_request)],
    summary="Synchronize public posts and Reels for a saved profile",
)
async def sync_hikerapi_content(
    profile_id: UUID,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: HikerAPIService = Depends(get_hikerapi_service),  # noqa: B008
    profile_store: HikerAPIProfileStore = Depends(get_hikerapi_profile_store),  # noqa: B008
) -> HikerAPISyncContentResponse:
    """Fetch public media and available engagement counts without fabricating private metrics."""
    principal, db = auth_ctx
    result = await profile_store.sync_content(
        db,
        owner_user_id=principal.user_id,
        profile_id=profile_id,
        service=service,
    )
    await db.commit()
    return result
