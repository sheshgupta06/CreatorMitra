"""Orchestration service for AI Reel Studio workflows, Brand Voice, and Content Library."""

import json
import time
import uuid
from datetime import UTC, datetime
from typing import cast

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.modules.ai_engine.provider import AIProviderProtocol, build_ai_provider
from app.modules.audience.schemas import AudienceInsightItem
from app.modules.audience.service import AudienceService
from app.modules.creators.repository import CreatorRepository
from app.modules.creators.schemas import CreatorProfileDetailResponse
from app.modules.creators.service import CreatorService
from app.modules.growth_strategy.schemas import GrowthStrategyResponse
from app.modules.growth_strategy.service import GrowthStrategyService
from app.modules.intelligence.schemas import IntelligenceOverviewResponse
from app.modules.intelligence.service import IntelligenceService
from app.modules.media.repository import MediaRepository
from app.modules.reel_studio.engine.brand_voice import resolve_brand_voice
from app.modules.reel_studio.engine.caption_generator import generate_reel_captions
from app.modules.reel_studio.engine.context_builder import ReelStudioContext
from app.modules.reel_studio.engine.hashtag_generator import generate_reel_hashtags
from app.modules.reel_studio.engine.hook_generator import generate_reel_hooks
from app.modules.reel_studio.engine.idea_generator import generate_reel_ideas
from app.modules.reel_studio.engine.repurposing import repurpose_creator_content
from app.modules.reel_studio.engine.scene_planner import generate_scene_plan
from app.modules.reel_studio.engine.script_generator import generate_reel_script
from app.modules.reel_studio.models import ReelContentVersion, ReelProject
from app.modules.reel_studio.repository import ReelStudioRepository
from app.modules.reel_studio.schemas import (
    AIProviderName,
    BrandVoiceProfilePayload,
    BrandVoiceResponse,
    CreateReelProjectRequest,
    EngineGenerationMode,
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
    GenerationMode,
    ProjectContentType,
    ProjectStatus,
    ReelContentVersionResponse,
    ReelLanguage,
    ReelProjectDetailResponse,
    ReelProjectsListResponse,
    ReelProjectSummary,
    RepurposeContentRequest,
    RepurposeContentResponse,
    UpdateReelProjectRequest,
)
from app.schemas.common import (
    ProvenanceSource,
    build_pagination_meta,
    build_provenance_metadata,
)


def _ephemeral_profile(owner_user_id: uuid.UUID) -> CreatorProfileDetailResponse:
    now = datetime.now(UTC)
    return CreatorProfileDetailResponse(
        id=owner_user_id,
        social_account_id=None,
        import_job_id=None,
        username="creator_workspace",
        display_name="Creator Workspace",
        bio=None,
        profile_picture_url=None,
        account_type="creator",
        followers_count=None,
        following_count=None,
        media_count=None,
        detected_niche="Creator Education",
        detected_category="Creator Education",
        provenance=build_provenance_metadata(
            source_type="user_upload",
            source_id=owner_user_id,
            external_source_ref=None,
            collected_at=now,
            license_reference="creator_manual_brief",
            data_freshness="live_workspace",
        ),
        created_at=now,
        updated_at=now,
        categories=[],
    )


def _serialize_project_summary(project: ReelProject) -> ReelProjectSummary:
    return ReelProjectSummary(
        id=project.id,
        creator_profile_id=project.creator_profile_id,
        source_type=cast(ProvenanceSource | None, project.source_type),
        title=project.title,
        topic=project.topic,
        content_category=project.content_category,
        content_type=cast(ProjectContentType, project.content_type),
        status=cast(ProjectStatus, project.status),
        duration_seconds=project.duration_seconds,
        language=cast(ReelLanguage, project.language),
        tone=project.tone,
        latest_version_number=project.latest_version_number,
        generation_mode=cast(GenerationMode, project.generation_mode),
        ai_provider=cast(AIProviderName, project.ai_provider),
        ai_model=project.ai_model,
        fallback_reason=project.fallback_reason,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def _serialize_version(ver: ReelContentVersion) -> ReelContentVersionResponse:
    return ReelContentVersionResponse(
        id=ver.id,
        version_number=ver.version_number,
        generation_mode=cast(GenerationMode, ver.generation_mode),
        ai_provider=cast(AIProviderName, ver.ai_provider),
        ai_model=ver.ai_model,
        fallback_reason=ver.fallback_reason,
        change_note=ver.change_note,
        content_json=dict(ver.content_json),
        created_at=ver.created_at,
    )


def _serialize_project_detail(project: ReelProject) -> ReelProjectDetailResponse:
    summary = _serialize_project_summary(project)
    sorted_versions = sorted(project.versions, key=lambda v: -v.version_number)
    return ReelProjectDetailResponse(
        **summary.model_dump(),
        target_audience=project.target_audience,
        content_objective=project.content_objective,
        content_format=project.content_format,
        cta_preference=project.cta_preference,
        brief_json=dict(project.brief_json),
        current_content_json=dict(project.current_content_json),
        versions=[_serialize_version(v) for v in sorted_versions],
    )


class ReelStudioService:
    """Coordinates Creator Context assembly, AI generation, fallback & private library storage."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        ai_provider: AIProviderProtocol | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._ai_provider = ai_provider

    def _resolve_provider(self) -> AIProviderProtocol:
        if self._ai_provider is not None:
            return self._ai_provider
        return build_ai_provider(self._settings)

    async def _resolve_profile_optional(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None,
        source_type: ProvenanceSource | None,
        require_persisted_profile: bool = False,
    ) -> tuple[CreatorProfileDetailResponse | None, ProvenanceSource | None]:
        creator_service = CreatorService()
        if creator_id is not None:
            profile = await creator_service.get_profile_by_id(
                db,
                creator_id=creator_id,
                owner_user_id=owner_user_id,
            )
            if source_type is not None and source_type != profile.provenance.source_type:
                raise AppException(
                    code="PROVENANCE_ISOLATION_VIOLATION",
                    message=(
                        f"Requested source_type '{source_type}' cannot be mixed with "
                        f"profile provenance '{profile.provenance.source_type}'."
                    ),
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                )
            return profile, profile.provenance.source_type

        repo = CreatorRepository(db)
        primary = await repo.get_primary_for_owner(
            owner_user_id=owner_user_id,
            source_type=source_type,
        )
        if primary is None:
            if require_persisted_profile:
                raise AppException(
                    code="CREATOR_PROFILE_NOT_FOUND",
                    message="No creator profile found for this account.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            return None, source_type

        detail = await creator_service.get_profile_by_id(
            db,
            creator_id=primary.id,
            owner_user_id=owner_user_id,
        )
        return detail, detail.provenance.source_type

    async def _build_context(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None,
        source_type: ProvenanceSource | None,
    ) -> tuple[ReelStudioContext, uuid.UUID | None, ProvenanceSource | None]:
        profile_detail, effective_source = await self._resolve_profile_optional(
            db,
            owner_user_id=owner_user_id,
            creator_id=creator_id,
            source_type=source_type,
            require_persisted_profile=False,
        )
        if profile_detail is None:
            return (
                ReelStudioContext(
                    profile=_ephemeral_profile(owner_user_id),
                    brand_voice=resolve_brand_voice(_ephemeral_profile(owner_user_id), None),
                    overview=None,
                    strategy=None,
                    audience_insights=[],
                ),
                None,
                effective_source,
            )

        studio_repo = ReelStudioRepository(db)
        saved_voice = await studio_repo.get_brand_voice(
            owner_user_id=owner_user_id,
            creator_profile_id=profile_detail.id,
        )
        voice = resolve_brand_voice(profile_detail, saved_voice)

        overview: IntelligenceOverviewResponse | None = None
        try:
            overview = await IntelligenceService().get_overview(
                db,
                owner_user_id=owner_user_id,
                creator_id=profile_detail.id,
                source_type=profile_detail.provenance.source_type,
            )
        except AppException:
            overview = None

        strategy: GrowthStrategyResponse | None = None
        try:
            strategy = await GrowthStrategyService(settings=self._settings).get_latest_strategy(
                db,
                owner_user_id=owner_user_id,
                creator_id=profile_detail.id,
                source_type=profile_detail.provenance.source_type,
            )
        except AppException:
            strategy = None

        audience_items: list[AudienceInsightItem] = []
        if profile_detail.provenance.source_type != "public_research":
            try:
                aud_resp = await AudienceService().list_audience_insights(
                    db,
                    owner_user_id=owner_user_id,
                    creator_id=profile_detail.id,
                    page=1,
                    page_size=5,
                    source_type=profile_detail.provenance.source_type,
                )
                audience_items = aud_resp.items
            except AppException:
                audience_items = []

        return (
            ReelStudioContext(
                profile=profile_detail,
                brand_voice=voice,
                overview=overview,
                strategy=strategy,
                audience_insights=audience_items,
            ),
            profile_detail.id,
            effective_source,
        )

    async def get_brand_voice(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None = None,
    ) -> BrandVoiceResponse:
        """Return creator's saved BrandVoice or clean profile-derived defaults."""
        profile, _ = await self._resolve_profile_optional(
            db,
            owner_user_id=owner_user_id,
            creator_id=creator_id,
            source_type=None,
            require_persisted_profile=True,
        )
        assert profile is not None
        saved = await ReelStudioRepository(db).get_brand_voice(
            owner_user_id=owner_user_id,
            creator_profile_id=profile.id,
        )
        return resolve_brand_voice(profile, saved)

    async def upsert_brand_voice(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: BrandVoiceProfilePayload,
    ) -> BrandVoiceResponse:
        """Save or update BrandVoice strictly scoped to authenticated owner."""
        profile, _ = await self._resolve_profile_optional(
            db,
            owner_user_id=owner_user_id,
            creator_id=payload.creator_id,
            source_type=None,
            require_persisted_profile=True,
        )
        assert profile is not None
        saved = await ReelStudioRepository(db).upsert_brand_voice(
            owner_user_id=owner_user_id,
            creator_profile_id=profile.id,
            payload=payload,
        )
        return resolve_brand_voice(profile, saved)

    async def generate_ideas(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: GenerateIdeasRequest,
    ) -> GenerateIdeasResponse:
        """Generate niche-specific Reel ideas and optionally save to Content Library."""
        t0 = time.monotonic()
        ctx, real_prof_id, eff_source = await self._build_context(
            db,
            owner_user_id=owner_user_id,
            creator_id=payload.creator_id,
            source_type=payload.source_type,
        )
        ideas, mode, provider_name, model_name, fallback_reason = await generate_reel_ideas(
            ctx,
            payload,
            provider=self._resolve_provider(),
            settings=self._settings,
        )
        repo = ReelStudioRepository(db)
        project_id: uuid.UUID | None = None
        content_dict = {"ideas": [i.model_dump(mode="json") for i in ideas]}

        if payload.save_to_library:
            proj = await repo.create_project_with_version(
                owner_user_id=owner_user_id,
                creator_profile_id=real_prof_id,
                source_type=eff_source,
                title=f"Reel Ideas: {payload.topic[:120]}",
                topic=payload.topic,
                content_category=payload.content_category,
                content_type="reel_idea",
                status_value="saved",
                target_audience=payload.target_audience,
                content_objective=payload.content_objective,
                duration_seconds=payload.duration_seconds,
                language=payload.language,
                tone=payload.tone,
                content_format=payload.content_format,
                cta_preference=payload.cta_preference,
                brief_json=payload.model_dump(mode="json"),
                content_json=content_dict,
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
                change_note="Generated Reel ideas batch",
            )
            project_id = proj.id
            for idea in ideas:
                await repo.create_asset(
                    owner_user_id=owner_user_id,
                    project_id=project_id,
                    creator_profile_id=real_prof_id,
                    asset_type="idea",
                    title=idea.title,
                    topic=idea.topic,
                    content_category=idea.category,
                    language=payload.language,
                    payload_json=idea.model_dump(mode="json"),
                    generation_mode=mode,
                    ai_provider=provider_name,
                    ai_model=model_name,
                    fallback_reason=fallback_reason,
                )

        await repo.log_generation_job(
            owner_user_id=owner_user_id,
            creator_profile_id=real_prof_id,
            project_id=project_id,
            workflow_type="ideas",
            input_brief_json=payload.model_dump(mode="json"),
            generation_mode=mode,
            ai_provider=provider_name,
            ai_model=model_name,
            fallback_reason=fallback_reason,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
        return GenerateIdeasResponse(
            creator_profile_id=ctx.profile.id,
            project_id=project_id,
            generation_mode=cast(EngineGenerationMode, mode),
            ai_provider=cast(AIProviderName, provider_name),
            ai_model=model_name,
            fallback_reason=fallback_reason,
            ideas=ideas,
        )

    async def generate_hooks(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: GenerateHooksRequest,
    ) -> GenerateHooksResponse:
        """Generate categorized opening hooks across 6 hook frameworks."""
        t0 = time.monotonic()
        ctx, real_prof_id, eff_source = await self._build_context(
            db,
            owner_user_id=owner_user_id,
            creator_id=payload.creator_id,
            source_type=payload.source_type,
        )
        hooks, mode, provider_name, model_name, fallback_reason = await generate_reel_hooks(
            ctx,
            payload,
            provider=self._resolve_provider(),
            settings=self._settings,
        )
        repo = ReelStudioRepository(db)
        project_id: uuid.UUID | None = None
        content_dict = {"hooks": [h.model_dump(mode="json") for h in hooks]}

        if payload.save_to_library:
            proj = await repo.create_project_with_version(
                owner_user_id=owner_user_id,
                creator_profile_id=real_prof_id,
                source_type=eff_source,
                title=f"Hooks: {payload.topic[:120]}",
                topic=payload.topic,
                content_category=payload.content_category,
                content_type="hook_pack",
                status_value="saved",
                target_audience=payload.target_audience,
                content_objective=payload.content_objective,
                duration_seconds=payload.duration_seconds,
                language=payload.language,
                tone=payload.tone,
                content_format=payload.content_format,
                cta_preference=payload.cta_preference,
                brief_json=payload.model_dump(mode="json"),
                content_json=content_dict,
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
                change_note="Generated opening hooks pack",
            )
            project_id = proj.id
            await repo.create_asset(
                owner_user_id=owner_user_id,
                project_id=project_id,
                creator_profile_id=real_prof_id,
                asset_type="hook",
                title=f"Hooks for {payload.topic[:120]}",
                topic=payload.topic,
                content_category=payload.content_category,
                language=payload.language,
                payload_json=content_dict,
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
            )

        await repo.log_generation_job(
            owner_user_id=owner_user_id,
            creator_profile_id=real_prof_id,
            project_id=project_id,
            workflow_type="hooks",
            input_brief_json=payload.model_dump(mode="json"),
            generation_mode=mode,
            ai_provider=provider_name,
            ai_model=model_name,
            fallback_reason=fallback_reason,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
        return GenerateHooksResponse(
            creator_profile_id=ctx.profile.id,
            project_id=project_id,
            generation_mode=cast(EngineGenerationMode, mode),
            ai_provider=cast(AIProviderName, provider_name),
            ai_model=model_name,
            fallback_reason=fallback_reason,
            hooks=hooks,
        )

    async def generate_script(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: GenerateScriptRequest,
    ) -> GenerateScriptResponse:
        """Generate duration-calibrated Reel script, scenes & separated voiceover."""
        t0 = time.monotonic()
        ctx, real_prof_id, eff_source = await self._build_context(
            db,
            owner_user_id=owner_user_id,
            creator_id=payload.creator_id,
            source_type=payload.source_type,
        )
        script, mode, provider_name, model_name, fallback_reason = await generate_reel_script(
            ctx,
            payload,
            provider=self._resolve_provider(),
            settings=self._settings,
        )
        repo = ReelStudioRepository(db)
        project_id: uuid.UUID | None = payload.project_id
        version_number: int | None = None
        script_dict = script.model_dump(mode="json")

        if payload.project_id is not None:
            updated = await repo.update_project_with_version(
                owner_user_id=owner_user_id,
                project_id=payload.project_id,
                title=script.reel_title,
                content_category=payload.content_category,
                duration_seconds=payload.duration_seconds,
                language=payload.language,
                tone=payload.tone,
                cta_preference=payload.cta_preference,
                content_json=script_dict,
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
                change_note="Regenerated script revision",
            )
            if updated is None:
                raise AppException(
                    code="REEL_PROJECT_NOT_FOUND",
                    message="Target Reel project was not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            project_id = updated.id
            version_number = updated.latest_version_number
        elif payload.save_to_library:
            created = await repo.create_project_with_version(
                owner_user_id=owner_user_id,
                creator_profile_id=real_prof_id,
                source_type=eff_source,
                title=script.reel_title,
                topic=payload.topic,
                content_category=payload.content_category,
                content_type="reel_script",
                status_value="draft",
                target_audience=payload.target_audience,
                content_objective=payload.content_objective,
                duration_seconds=payload.duration_seconds,
                language=payload.language,
                tone=payload.tone,
                content_format=payload.content_format,
                cta_preference=payload.cta_preference,
                brief_json=payload.model_dump(mode="json"),
                content_json=script_dict,
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
                change_note="Generated initial Reel script",
            )
            project_id = created.id
            version_number = created.latest_version_number
            await repo.create_asset(
                owner_user_id=owner_user_id,
                project_id=project_id,
                creator_profile_id=real_prof_id,
                asset_type="script",
                title=script.reel_title,
                topic=payload.topic,
                content_category=payload.content_category,
                language=payload.language,
                payload_json=script_dict,
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
                status_value="draft",
            )
            await repo.create_asset(
                owner_user_id=owner_user_id,
                project_id=project_id,
                creator_profile_id=real_prof_id,
                asset_type="voiceover",
                title=f"Voiceover: {script.reel_title[:160]}",
                topic=payload.topic,
                content_category=payload.content_category,
                language=payload.language,
                payload_json=script.voiceover.model_dump(mode="json"),
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
                status_value="draft",
            )

        await repo.log_generation_job(
            owner_user_id=owner_user_id,
            creator_profile_id=real_prof_id,
            project_id=project_id,
            workflow_type="script",
            input_brief_json=payload.model_dump(mode="json"),
            generation_mode=mode,
            ai_provider=provider_name,
            ai_model=model_name,
            fallback_reason=fallback_reason,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
        return GenerateScriptResponse(
            creator_profile_id=ctx.profile.id,
            project_id=project_id,
            version_number=version_number,
            generation_mode=cast(EngineGenerationMode, mode),
            ai_provider=cast(AIProviderName, provider_name),
            ai_model=model_name,
            fallback_reason=fallback_reason,
            script=script,
        )

    async def generate_captions(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: GenerateCaptionsRequest,
    ) -> GenerateCaptionsResponse:
        """Generate multi-style Instagram captions and ethical CTA options."""
        t0 = time.monotonic()
        ctx, real_prof_id, eff_source = await self._build_context(
            db,
            owner_user_id=owner_user_id,
            creator_id=payload.creator_id,
            source_type=payload.source_type,
        )
        captions, ctas, mode, provider_name, model_name, fallback_reason = (
            await generate_reel_captions(
                ctx,
                payload,
                provider=self._resolve_provider(),
                settings=self._settings,
            )
        )
        repo = ReelStudioRepository(db)
        project_id: uuid.UUID | None = None
        content_dict = {
            "captions": [c.model_dump(mode="json") for c in captions],
            "cta_options": ctas,
        }
        if payload.save_to_library:
            proj = await repo.create_project_with_version(
                owner_user_id=owner_user_id,
                creator_profile_id=real_prof_id,
                source_type=eff_source,
                title=f"Captions: {payload.topic[:120]}",
                topic=payload.topic,
                content_category=payload.content_category,
                content_type="caption_pack",
                status_value="saved",
                target_audience=payload.target_audience,
                content_objective=payload.content_objective,
                duration_seconds=payload.duration_seconds,
                language=payload.language,
                tone=payload.tone,
                content_format=payload.content_format,
                cta_preference=payload.cta_preference,
                brief_json=payload.model_dump(mode="json"),
                content_json=content_dict,
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
                change_note="Generated captions & CTA pack",
            )
            project_id = proj.id
            await repo.create_asset(
                owner_user_id=owner_user_id,
                project_id=project_id,
                creator_profile_id=real_prof_id,
                asset_type="caption",
                title=f"Captions: {payload.topic[:120]}",
                topic=payload.topic,
                content_category=payload.content_category,
                language=payload.language,
                payload_json=content_dict,
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
            )

        await repo.log_generation_job(
            owner_user_id=owner_user_id,
            creator_profile_id=real_prof_id,
            project_id=project_id,
            workflow_type="captions",
            input_brief_json=payload.model_dump(mode="json"),
            generation_mode=mode,
            ai_provider=provider_name,
            ai_model=model_name,
            fallback_reason=fallback_reason,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
        return GenerateCaptionsResponse(
            creator_profile_id=ctx.profile.id,
            project_id=project_id,
            generation_mode=cast(EngineGenerationMode, mode),
            ai_provider=cast(AIProviderName, provider_name),
            ai_model=model_name,
            fallback_reason=fallback_reason,
            captions=captions,
            cta_options=ctas,
        )

    async def generate_hashtags(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: GenerateHashtagsRequest,
    ) -> GenerateHashtagsResponse:
        """Generate categorized Broad, Niche & Topic-Specific hashtags."""
        t0 = time.monotonic()
        ctx, real_prof_id, eff_source = await self._build_context(
            db,
            owner_user_id=owner_user_id,
            creator_id=payload.creator_id,
            source_type=payload.source_type,
        )
        hashtags, mode, provider_name, model_name, fallback_reason = (
            await generate_reel_hashtags(
                ctx,
                payload,
                provider=self._resolve_provider(),
                settings=self._settings,
            )
        )
        repo = ReelStudioRepository(db)
        project_id: uuid.UUID | None = None
        tag_dict = hashtags.model_dump(mode="json")

        if payload.save_to_library:
            proj = await repo.create_project_with_version(
                owner_user_id=owner_user_id,
                creator_profile_id=real_prof_id,
                source_type=eff_source,
                title=f"Hashtags: {payload.topic[:120]}",
                topic=payload.topic,
                content_category=payload.content_category,
                content_type="hashtag_pack",
                status_value="saved",
                target_audience=payload.target_audience,
                content_objective=payload.content_objective,
                duration_seconds=payload.duration_seconds,
                language=payload.language,
                tone=payload.tone,
                content_format=payload.content_format,
                cta_preference=payload.cta_preference,
                brief_json=payload.model_dump(mode="json"),
                content_json=tag_dict,
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
                change_note="Generated hashtag pack",
            )
            project_id = proj.id
            await repo.create_asset(
                owner_user_id=owner_user_id,
                project_id=project_id,
                creator_profile_id=real_prof_id,
                asset_type="hashtags",
                title=f"Hashtags: {payload.topic[:120]}",
                topic=payload.topic,
                content_category=payload.content_category,
                language=payload.language,
                payload_json=tag_dict,
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
            )

        await repo.log_generation_job(
            owner_user_id=owner_user_id,
            creator_profile_id=real_prof_id,
            project_id=project_id,
            workflow_type="hashtags",
            input_brief_json=payload.model_dump(mode="json"),
            generation_mode=mode,
            ai_provider=provider_name,
            ai_model=model_name,
            fallback_reason=fallback_reason,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
        return GenerateHashtagsResponse(
            creator_profile_id=ctx.profile.id,
            project_id=project_id,
            generation_mode=cast(EngineGenerationMode, mode),
            ai_provider=cast(AIProviderName, provider_name),
            ai_model=model_name,
            fallback_reason=fallback_reason,
            hashtags=hashtags,
        )

    async def generate_scenes(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: GenerateScenesRequest,
    ) -> GenerateScenesResponse:
        """Generate scene-by-scene visual plan + clean separated voiceover text."""
        t0 = time.monotonic()
        ctx, real_prof_id, eff_source = await self._build_context(
            db,
            owner_user_id=owner_user_id,
            creator_id=payload.creator_id,
            source_type=payload.source_type,
        )
        scenes, total_dur, vo, mode, provider_name, model_name, fallback_reason = (
            await generate_scene_plan(
                ctx,
                payload,
                provider=self._resolve_provider(),
                settings=self._settings,
            )
        )
        repo = ReelStudioRepository(db)
        project_id: uuid.UUID | None = None
        scene_dict = {
            "scenes": [s.model_dump(mode="json") for s in scenes],
            "voiceover": vo.model_dump(mode="json"),
            "total_scene_duration_seconds": total_dur,
        }
        if payload.save_to_library:
            proj = await repo.create_project_with_version(
                owner_user_id=owner_user_id,
                creator_profile_id=real_prof_id,
                source_type=eff_source,
                title=f"Scene Plan: {payload.topic[:120]}",
                topic=payload.topic,
                content_category=payload.content_category,
                content_type="scene_plan",
                status_value="draft",
                target_audience=payload.target_audience,
                content_objective=payload.content_objective,
                duration_seconds=payload.duration_seconds,
                language=payload.language,
                tone=payload.tone,
                content_format=payload.content_format,
                cta_preference=payload.cta_preference,
                brief_json=payload.model_dump(mode="json"),
                content_json=scene_dict,
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
                change_note="Generated scene plan & voiceover",
            )
            project_id = proj.id
            await repo.create_asset(
                owner_user_id=owner_user_id,
                project_id=project_id,
                creator_profile_id=real_prof_id,
                asset_type="scene_plan",
                title=f"Scene Plan: {payload.topic[:120]}",
                topic=payload.topic,
                content_category=payload.content_category,
                language=payload.language,
                payload_json=scene_dict,
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
            )

        await repo.log_generation_job(
            owner_user_id=owner_user_id,
            creator_profile_id=real_prof_id,
            project_id=project_id,
            workflow_type="scenes",
            input_brief_json=payload.model_dump(mode="json"),
            generation_mode=mode,
            ai_provider=provider_name,
            ai_model=model_name,
            fallback_reason=fallback_reason,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
        return GenerateScenesResponse(
            creator_profile_id=ctx.profile.id,
            project_id=project_id,
            generation_mode=cast(EngineGenerationMode, mode),
            ai_provider=cast(AIProviderName, provider_name),
            ai_model=model_name,
            fallback_reason=fallback_reason,
            estimated_duration=payload.duration_seconds,
            total_scene_duration_seconds=total_dur,
            scenes=scenes,
            voiceover=vo,
        )

    async def repurpose_content(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: RepurposeContentRequest,
    ) -> RepurposeContentResponse:
        """Transform owned CreatorMedia, ReelProject, or pasted creator draft into target format."""
        t0 = time.monotonic()
        ctx, real_prof_id, eff_source = await self._build_context(
            db,
            owner_user_id=owner_user_id,
            creator_id=payload.creator_id,
            source_type=payload.source_type,
        )
        repo = ReelStudioRepository(db)

        source_text: str
        source_label: str
        source_provenance: ProvenanceSource | str = eff_source or "creator_draft"

        if payload.source_media_id is not None:
            media = await MediaRepository(db).get_media_with_metrics_for_owner(
                media_id=payload.source_media_id,
                owner_user_id=owner_user_id,
            )
            if media is None:
                raise AppException(
                    code="CREATOR_MEDIA_NOT_FOUND",
                    message="Source creator media item was not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            if (
                payload.source_type is not None
                and payload.source_type != media.source_type
            ):
                raise AppException(
                    code="PROVENANCE_ISOLATION_VIOLATION",
                    message=(
                        f"Requested source_type '{payload.source_type}' conflicts with media "
                        f"provenance '{media.source_type}'."
                    ),
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                )
            if not (media.caption and media.caption.strip()):
                raise AppException(
                    code="REPURPOSE_SOURCE_EMPTY",
                    message="Selected creator media has no caption text to repurpose.",
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                )
            source_text = media.caption
            source_label = f"CreatorMedia ({media.external_media_id or media.id})"
            source_provenance = media.source_type
            eff_source = cast(ProvenanceSource, media.source_type)
        elif payload.source_project_id is not None:
            src_proj = await repo.get_project_by_id(
                owner_user_id=owner_user_id,
                project_id=payload.source_project_id,
            )
            if src_proj is None:
                raise AppException(
                    code="REEL_PROJECT_NOT_FOUND",
                    message="Source Reel project was not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            source_text = f"{src_proj.title}. {json.dumps(src_proj.current_content_json)[:1200]}"
            source_label = f"ReelProject ({src_proj.title})"
            source_provenance = src_proj.source_type or "creator_draft"
        elif payload.source_text and payload.source_text.strip():
            source_text = payload.source_text.strip()
            source_label = "Creator Draft Text"
        else:
            raise AppException(
                code="REPURPOSE_SOURCE_REQUIRED",
                message="Provide source_media_id, source_project_id, or non-empty source_text.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

        repurposed, mode, provider_name, model_name, fallback_reason = (
            await repurpose_creator_content(
                ctx,
                payload,
                source_text=source_text,
                source_label=source_label,
                source_provenance=source_provenance,
                provider=self._resolve_provider(),
                settings=self._settings,
            )
        )

        project_id: uuid.UUID | None = None
        rep_dict = repurposed.model_dump(mode="json")
        if payload.save_to_library:
            proj = await repo.create_project_with_version(
                owner_user_id=owner_user_id,
                creator_profile_id=real_prof_id,
                source_type=eff_source,
                title=repurposed.title,
                topic=source_label[:200],
                content_category=ctx.top_category_label(),
                content_type="repurposed_content",
                status_value="saved",
                target_audience=ctx.brand_voice.audience_type,
                content_objective="Repurpose owned creator asset cleanly",
                duration_seconds=payload.duration_seconds,
                language=payload.language,
                tone=payload.tone,
                content_format=payload.target_format,
                cta_preference=repurposed.cta_suggestion,
                brief_json=payload.model_dump(mode="json"),
                content_json=rep_dict,
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
                change_note=f"Repurposed into {payload.target_format}",
            )
            project_id = proj.id
            await repo.create_asset(
                owner_user_id=owner_user_id,
                project_id=project_id,
                creator_profile_id=real_prof_id,
                asset_type="repurpose",
                title=repurposed.title,
                topic=source_label[:200],
                content_category=ctx.top_category_label(),
                language=payload.language,
                payload_json=rep_dict,
                generation_mode=mode,
                ai_provider=provider_name,
                ai_model=model_name,
                fallback_reason=fallback_reason,
            )

        await repo.log_generation_job(
            owner_user_id=owner_user_id,
            creator_profile_id=real_prof_id,
            project_id=project_id,
            workflow_type="repurpose",
            input_brief_json=payload.model_dump(mode="json"),
            generation_mode=mode,
            ai_provider=provider_name,
            ai_model=model_name,
            fallback_reason=fallback_reason,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
        return RepurposeContentResponse(
            creator_profile_id=ctx.profile.id,
            project_id=project_id,
            generation_mode=cast(EngineGenerationMode, mode),
            ai_provider=cast(AIProviderName, provider_name),
            ai_model=model_name,
            fallback_reason=fallback_reason,
            repurposed=repurposed,
        )

    async def list_projects(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        search: str | None = None,
        content_type: ProjectContentType | None = None,
        content_category: str | None = None,
        status_value: ProjectStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> ReelProjectsListResponse:
        """List searchable, filterable Content Library projects + live studio stats."""
        repo = ReelStudioRepository(db)
        rows, total = await repo.list_projects_paginated(
            owner_user_id=owner_user_id,
            search=search,
            content_type=content_type,
            content_category=content_category,
            status_value=status_value,
            page=page,
            page_size=page_size,
        )
        stats = await repo.get_dashboard_stats(owner_user_id=owner_user_id)
        return ReelProjectsListResponse(
            items=[_serialize_project_summary(p) for p in rows],
            pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total),
            stats=stats,
        )

    async def create_project(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: CreateReelProjectRequest,
    ) -> ReelProjectDetailResponse:
        """Create and persist a manual or edited project directly in Content Library."""
        profile_detail, eff_source = await self._resolve_profile_optional(
            db,
            owner_user_id=owner_user_id,
            creator_id=payload.creator_id,
            source_type=payload.source_type,
            require_persisted_profile=False,
        )
        real_prof_id = profile_detail.id if profile_detail is not None else None
        project = await ReelStudioRepository(db).create_project_with_version(
            owner_user_id=owner_user_id,
            creator_profile_id=real_prof_id,
            source_type=eff_source,
            title=payload.title,
            topic=payload.topic,
            content_category=payload.content_category,
            content_type=payload.content_type,
            status_value=payload.status,
            target_audience=payload.target_audience,
            content_objective=payload.content_objective,
            duration_seconds=payload.duration_seconds,
            language=payload.language,
            tone=payload.tone,
            content_format=payload.content_format,
            cta_preference=payload.cta_preference,
            brief_json=payload.brief_json,
            content_json=payload.content_json,
            generation_mode=payload.generation_mode,
            ai_provider=payload.ai_provider,
            ai_model=None,
            fallback_reason=None,
            change_note=payload.change_note,
        )
        return _serialize_project_detail(project)

    async def get_project(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        project_id: uuid.UUID,
    ) -> ReelProjectDetailResponse:
        """Retrieve a specific Content Library project owned by caller."""
        project = await ReelStudioRepository(db).get_project_by_id(
            owner_user_id=owner_user_id,
            project_id=project_id,
        )
        if project is None:
            raise AppException(
                code="REEL_PROJECT_NOT_FOUND",
                message="Reel project was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return _serialize_project_detail(project)

    async def update_project(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        project_id: uuid.UUID,
        payload: UpdateReelProjectRequest,
    ) -> ReelProjectDetailResponse:
        """Save user edits, archive status, or updated script JSON cleanly."""
        updated = await ReelStudioRepository(db).update_project_with_version(
            owner_user_id=owner_user_id,
            project_id=project_id,
            title=payload.title,
            content_category=payload.content_category,
            status_value=payload.status,
            duration_seconds=payload.duration_seconds,
            language=payload.language,
            tone=payload.tone,
            cta_preference=payload.cta_preference,
            content_json=payload.content_json,
            generation_mode="user_edited",
            ai_provider="manual",
            change_note=payload.change_note,
        )
        if updated is None:
            raise AppException(
                code="REEL_PROJECT_NOT_FOUND",
                message="Reel project was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return _serialize_project_detail(updated)

    async def delete_project(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        project_id: uuid.UUID,
    ) -> None:
        """Delete a Reel Studio project strictly validating caller ownership."""
        repo = ReelStudioRepository(db)
        project = await repo.get_project_by_id(
            owner_user_id=owner_user_id,
            project_id=project_id,
        )
        if project is None:
            raise AppException(
                code="REEL_PROJECT_NOT_FOUND",
                message="Reel project was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        await repo.delete_project(project=project)
