"""Authenticated API v1 router exposing the 14 AI Reel Studio endpoints."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.security import (
    AuthenticatedPrincipal,
    get_active_principal_and_db,
    verify_csrf_request,
)
from app.modules.reel_studio.schemas import (
    BrandVoiceProfilePayload,
    BrandVoiceResponse,
    CreateReelProjectRequest,
    GenerateCaptionsRequest,
    GenerateCaptionsResponse,
    GenerateHashtagsRequest,
    GenerateHashtagsResponse,
    GenerateHooksRequest,
    GenerateHooksResponse,
    GenerateIdeasRequest,
    GenerateIdeasResponse,
    GenerateScenesRequest,
    GenerateScenesResponse,
    GenerateScriptRequest,
    GenerateScriptResponse,
    ProjectContentType,
    ProjectStatus,
    ReelProjectDetailResponse,
    ReelProjectsListResponse,
    RepurposeContentRequest,
    RepurposeContentResponse,
    UpdateReelProjectRequest,
)
from app.modules.reel_studio.service import ReelStudioService

router = APIRouter(prefix="/reel-studio", tags=["reel-studio"])


def get_reel_studio_service(
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> ReelStudioService:
    """Provide ReelStudioService configured with active application settings."""
    return ReelStudioService(settings=settings)


@router.post(
    "/ideas/generate",
    response_model=GenerateIdeasResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate personalized niche-specific Reel ideas",
)
async def generate_ideas(
    payload: GenerateIdeasRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: ReelStudioService = Depends(get_reel_studio_service),  # noqa: B008
) -> GenerateIdeasResponse:
    """Generate personalized Reel ideas via configured AI provider or honest fallback."""
    principal, db = auth_ctx
    result = await service.generate_ideas(db, owner_user_id=principal.user_id, payload=payload)
    await db.commit()
    return result


@router.post(
    "/hooks/generate",
    response_model=GenerateHooksResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate categorized Reel opening hooks",
)
async def generate_hooks(
    payload: GenerateHooksRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: ReelStudioService = Depends(get_reel_studio_service),  # noqa: B008
) -> GenerateHooksResponse:
    """Generate curiosity, educational, storytelling, problem, question & contrarian hooks."""
    principal, db = auth_ctx
    result = await service.generate_hooks(db, owner_user_id=principal.user_id, payload=payload)
    await db.commit()
    return result


@router.post(
    "/scripts/generate",
    response_model=GenerateScriptResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate complete duration-calibrated Reel script",
)
async def generate_script(
    payload: GenerateScriptRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: ReelStudioService = Depends(get_reel_studio_service),  # noqa: B008
) -> GenerateScriptResponse:
    """Generate structured script, scene plan, separated voiceover narration & CTA."""
    principal, db = auth_ctx
    result = await service.generate_script(db, owner_user_id=principal.user_id, payload=payload)
    await db.commit()
    return result


@router.post(
    "/captions/generate",
    response_model=GenerateCaptionsResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate multi-style Instagram captions & ethical CTAs",
)
async def generate_captions(
    payload: GenerateCaptionsRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: ReelStudioService = Depends(get_reel_studio_service),  # noqa: B008
) -> GenerateCaptionsResponse:
    """Generate short, detailed, educational, storytelling, promotional captions & CTAs."""
    principal, db = auth_ctx
    result = await service.generate_captions(db, owner_user_id=principal.user_id, payload=payload)
    await db.commit()
    return result


@router.post(
    "/hashtags/generate",
    response_model=GenerateHashtagsResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate grouped Broad, Niche, and Topic-Specific hashtags",
)
async def generate_hashtags(
    payload: GenerateHashtagsRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: ReelStudioService = Depends(get_reel_studio_service),  # noqa: B008
) -> GenerateHashtagsResponse:
    """Generate categorized hashtags grounded in creator niche and topic."""
    principal, db = auth_ctx
    result = await service.generate_hashtags(db, owner_user_id=principal.user_id, payload=payload)
    await db.commit()
    return result


@router.post(
    "/scenes/generate",
    response_model=GenerateScenesResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate scene-by-scene Reel shot plan & voiceover script",
)
async def generate_scenes(
    payload: GenerateScenesRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: ReelStudioService = Depends(get_reel_studio_service),  # noqa: B008
) -> GenerateScenesResponse:
    """Break a Reel into duration-aligned visual scenes and clean narration script."""
    principal, db = auth_ctx
    result = await service.generate_scenes(db, owner_user_id=principal.user_id, payload=payload)
    await db.commit()
    return result


@router.post(
    "/repurpose",
    response_model=RepurposeContentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Repurpose creator-owned post, script, or caption into new formats",
)
async def repurpose_content(
    payload: RepurposeContentRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: ReelStudioService = Depends(get_reel_studio_service),  # noqa: B008
) -> RepurposeContentResponse:
    """Repurpose creator-owned content strictly preserving ownership and provenance."""
    principal, db = auth_ctx
    result = await service.repurpose_content(db, owner_user_id=principal.user_id, payload=payload)
    await db.commit()
    return result


@router.get(
    "/projects",
    response_model=ReelProjectsListResponse,
    summary="List searchable Content Library projects and studio counts",
)
async def list_reel_projects(
    search: Annotated[str | None, Query()] = None,
    content_type: Annotated[ProjectContentType | None, Query()] = None,
    content_category: Annotated[str | None, Query()] = None,
    project_status: Annotated[ProjectStatus | None, Query(alias="status")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: ReelStudioService = Depends(get_reel_studio_service),  # noqa: B008
) -> ReelProjectsListResponse:
    """Search, filter, and paginate authenticated creator's private Content Library."""
    principal, db = auth_ctx
    return await service.list_projects(
        db,
        owner_user_id=principal.user_id,
        search=search,
        content_type=content_type,
        content_category=content_category,
        status_value=project_status,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/projects",
    response_model=ReelProjectDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a new custom or edited project to Content Library",
)
async def create_reel_project(
    payload: CreateReelProjectRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: ReelStudioService = Depends(get_reel_studio_service),  # noqa: B008
) -> ReelProjectDetailResponse:
    """Persist a manually authored or edited Reel Studio project."""
    principal, db = auth_ctx
    result = await service.create_project(db, owner_user_id=principal.user_id, payload=payload)
    await db.commit()
    return result


@router.get(
    "/projects/{project_id}",
    response_model=ReelProjectDetailResponse,
    summary="Retrieve a saved Content Library project and its versions",
)
async def get_reel_project(
    project_id: uuid.UUID,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: ReelStudioService = Depends(get_reel_studio_service),  # noqa: B008
) -> ReelProjectDetailResponse:
    """Return owned project detail or fail closed with 404."""
    principal, db = auth_ctx
    return await service.get_project(db, owner_user_id=principal.user_id, project_id=project_id)


@router.patch(
    "/projects/{project_id}",
    response_model=ReelProjectDetailResponse,
    summary="Edit, save, or archive a Content Library project",
)
async def update_reel_project(
    project_id: uuid.UUID,
    payload: UpdateReelProjectRequest,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: ReelStudioService = Depends(get_reel_studio_service),  # noqa: B008
) -> ReelProjectDetailResponse:
    """Apply user edits or archive transitions and append version snapshot."""
    principal, db = auth_ctx
    result = await service.update_project(
        db, owner_user_id=principal.user_id, project_id=project_id, payload=payload
    )
    await db.commit()
    return result


@router.delete(
    "/projects/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a saved Content Library project",
)
async def delete_reel_project(
    project_id: uuid.UUID,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: ReelStudioService = Depends(get_reel_studio_service),  # noqa: B008
) -> Response:
    """Delete an owned project permanently under RLS ownership check."""
    principal, db = auth_ctx
    await service.delete_project(db, owner_user_id=principal.user_id, project_id=project_id)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/brand-voice",
    response_model=BrandVoiceResponse,
    summary="Retrieve creator Brand Voice preferences",
)
async def get_brand_voice(
    creator_id: Annotated[uuid.UUID | None, Query()] = None,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: ReelStudioService = Depends(get_reel_studio_service),  # noqa: B008
) -> BrandVoiceResponse:
    """Return persisted Brand Voice configuration or clean profile-derived defaults."""
    principal, db = auth_ctx
    return await service.get_brand_voice(
        db, owner_user_id=principal.user_id, creator_id=creator_id
    )


@router.put(
    "/brand-voice",
    response_model=BrandVoiceResponse,
    summary="Save or update creator Brand Voice preferences",
)
async def upsert_brand_voice(
    payload: BrandVoiceProfilePayload,
    _: None = Depends(verify_csrf_request),  # noqa: B008
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    service: ReelStudioService = Depends(get_reel_studio_service),  # noqa: B008
) -> BrandVoiceResponse:
    """Persist per-creator brand personality, tone, language & preferred/avoided words."""
    principal, db = auth_ctx
    result = await service.upsert_brand_voice(
        db, owner_user_id=principal.user_id, payload=payload
    )
    await db.commit()
    return result
