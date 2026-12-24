"""Orchestration service for AI Growth Strategy generation, retrieval, and feedback."""

import uuid
from datetime import UTC, date, datetime, time
from typing import cast

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.modules.ai_engine.provider import AIProviderProtocol, build_ai_provider
from app.modules.audience.schemas import AudienceInsightItem
from app.modules.audience.service import AudienceService
from app.modules.creators.schemas import CreatorProfileDetailResponse
from app.modules.creators.service import CreatorService
from app.modules.growth_strategy.engine.content_ideas import generate_content_ideas
from app.modules.growth_strategy.engine.context_builder import StrategyAnalysisContext
from app.modules.growth_strategy.engine.strategy_generator import generate_strategy_bundle
from app.modules.growth_strategy.models import (
    ActionPlan,
    ActionPlanTask,
    GeneratedContentIdea,
    GrowthRecommendation,
    GrowthStrategy,
    GrowthStrategyVersion,
)
from app.modules.growth_strategy.repository import GrowthStrategyRepository
from app.modules.growth_strategy.schemas import (
    ActionPlanBundleResponse,
    ActionPlanResponse,
    ActionPlanTaskResponse,
    AIProviderName,
    ConfidenceLevel,
    ContentIdeaFormat,
    ContentIdeasListResponse,
    EffortLevel,
    FeedbackStatus,
    GenerateContentIdeasRequest,
    GeneratedContentIdeaResponse,
    GenerateGrowthStrategyRequest,
    GenerationMode,
    GrowthRecommendationResponse,
    GrowthStrategyResponse,
    ImpactLevel,
    KPIBenchmarkItem,
    PlanHorizon,
    PriorityLevel,
    RecommendationCategory,
    RecommendationEvidenceItem,
    RecommendationFeedbackRequest,
    RecommendationFeedbackSummary,
    RecommendationsListResponse,
    RoadmapPhaseItem,
    StrategyNarrativeDocument,
    TaskStatus,
)
from app.modules.intelligence.service import IntelligenceService
from app.schemas.common import (
    ProvenanceMetadata,
    ProvenanceSource,
    build_pagination_meta,
    build_provenance_metadata,
)


def _provenance_from_strategy(
    strategy: GrowthStrategy,
    *,
    fallback_collected_at: datetime,
) -> ProvenanceMetadata:
    profile = strategy.creator_profile
    if profile is not None:
        return build_provenance_metadata(
            source_type=profile.source_type,
            source_id=profile.source_id,
            external_source_ref=profile.external_source_ref,
            collected_at=profile.collected_at,
            license_reference=profile.license_reference,
            data_freshness=profile.data_freshness,
        )
    data_source = strategy.data_source
    return build_provenance_metadata(
        source_type=strategy.source_type,
        source_id=strategy.source_id,
        external_source_ref=data_source.origin_url if data_source is not None else None,
        collected_at=fallback_collected_at,
        license_reference=(
            data_source.license_reference if data_source is not None else "owner_verified_source"
        ),
        data_freshness="snapshot",
    )


def _serialize_recommendation(rec: GrowthRecommendation) -> GrowthRecommendationResponse:
    latest_fb = None
    if rec.feedback_entries:
        fb = max(rec.feedback_entries, key=lambda item: item.updated_at)
        latest_fb = RecommendationFeedbackSummary(
            id=fb.id,
            helpful=fb.helpful,
            status=cast(FeedbackStatus, fb.status),
            comment=fb.comment,
            updated_at=fb.updated_at,
        )
    evidence = [RecommendationEvidenceItem.model_validate(item) for item in rec.evidence_json]
    return GrowthRecommendationResponse(
        id=rec.id,
        strategy_version_id=rec.strategy_version_id,
        creator_profile_id=rec.creator_profile_id,
        category=cast(RecommendationCategory, rec.category),
        title=rec.title,
        priority=cast(PriorityLevel, rec.priority),
        priority_score=float(rec.priority_score),
        impact_level=cast(ImpactLevel, rec.impact_level),
        effort_level=cast(EffortLevel, rec.effort_level),
        confidence_level=cast(ConfidenceLevel, rec.confidence_level),
        evidence=evidence,
        reasoning=rec.reasoning,
        expected_direction=rec.expected_direction,
        required_action=rec.required_action,
        measurement_method=rec.measurement_method,
        source_type=cast(ProvenanceSource, rec.source_type),
        feedback=latest_fb,
        created_at=rec.created_at,
    )


def _serialize_content_idea(idea: GeneratedContentIdea) -> GeneratedContentIdeaResponse:
    return GeneratedContentIdeaResponse(
        id=idea.id,
        strategy_version_id=idea.strategy_version_id,
        creator_profile_id=idea.creator_profile_id,
        title=idea.title,
        format_type=cast(ContentIdeaFormat, idea.format_type),
        opening_hook=idea.opening_hook,
        video_outline=list(idea.video_outline_json),
        caption_draft=idea.caption_draft,
        cta_suggestion=idea.cta_suggestion,
        content_category=idea.content_category,
        intended_audience=idea.intended_audience,
        content_objective=idea.content_objective,
        supporting_evidence=idea.supporting_evidence,
        generation_mode=cast(GenerationMode, idea.generation_mode),
        ai_provider=cast(AIProviderName, idea.ai_provider),
        source_type=cast(ProvenanceSource, idea.source_type),
        created_at=idea.created_at,
    )


def _serialize_task(task: ActionPlanTask) -> ActionPlanTaskResponse:
    return ActionPlanTaskResponse(
        id=task.id,
        action_plan_id=task.action_plan_id,
        day_number=task.day_number,
        week_number=task.week_number,
        title=task.title,
        description=task.description,
        priority=cast(PriorityLevel, task.priority),
        estimated_effort_minutes=task.estimated_effort_minutes,
        status=cast(TaskStatus, task.status),
        expected_outcome=task.expected_outcome,
        completed_at=task.completed_at,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


def _serialize_action_plan(
    plan: ActionPlan,
    *,
    provenance: ProvenanceMetadata,
) -> ActionPlanResponse:
    sorted_tasks = sorted(plan.tasks, key=lambda item: (item.day_number, item.created_at))
    return ActionPlanResponse(
        id=plan.id,
        strategy_version_id=plan.strategy_version_id,
        creator_profile_id=plan.creator_profile_id,
        plan_horizon=cast(PlanHorizon, plan.plan_horizon),
        title=plan.title,
        summary=plan.summary,
        target_kpis=[KPIBenchmarkItem.model_validate(item) for item in plan.target_kpis_json],
        roadmap_phases=[RoadmapPhaseItem.model_validate(item) for item in plan.roadmap_phases_json],
        tasks=[_serialize_task(task) for task in sorted_tasks],
        source_type=provenance.source_type,
        created_at=plan.created_at,
    )


def _serialize_strategy_version(version: GrowthStrategyVersion) -> GrowthStrategyResponse:
    provenance = _provenance_from_strategy(
        version.strategy,
        fallback_collected_at=version.created_at,
    )
    narrative = StrategyNarrativeDocument.model_validate(version.summary_json)
    recommendations = sorted(
        version.recommendations,
        key=lambda item: (-float(item.priority_score), item.created_at),
    )
    plans = [_serialize_action_plan(plan, provenance=provenance) for plan in version.action_plans]
    plan_7 = next((p for p in plans if p.plan_horizon == "7_day"), None)
    plan_30 = next((p for p in plans if p.plan_horizon == "30_day"), None)
    ideas = sorted(
        version.content_ideas,
        key=lambda item: (item.created_at, item.id),
    )

    return GrowthStrategyResponse(
        strategy_id=version.strategy_id,
        version_id=version.id,
        version_number=version.version_number,
        creator_profile_id=version.creator_profile_id,
        generation_mode=cast(GenerationMode, version.generation_mode),
        ai_provider=cast(AIProviderName, version.ai_provider),
        ai_model=version.ai_model,
        fallback_reason=version.fallback_reason,
        sample_size=version.sample_size,
        confidence_level=cast(ConfidenceLevel, version.confidence_level),
        coverage_ratio=float(version.coverage_ratio),
        analysis_period_start=version.analysis_period_start,
        analysis_period_end=version.analysis_period_end,
        narrative=narrative,
        recommendations=[_serialize_recommendation(rec) for rec in recommendations],
        content_ideas=[_serialize_content_idea(idea) for idea in ideas],
        action_plan_7_day=plan_7,
        action_plan_30_day=plan_30,
        provenance=provenance,
        created_at=version.created_at,
    )


class GrowthStrategyService:
    """Coordinates Creator Intelligence assembly, AI/fallback synthesis, and tenant persistence."""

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

    async def _resolve_profile(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None,
        source_type: ProvenanceSource | None,
    ) -> CreatorProfileDetailResponse:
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
            return profile
        return await creator_service.get_my_profile(
            db,
            owner_user_id=owner_user_id,
            source_type=source_type,
        )

    async def _build_analysis_context(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        profile: CreatorProfileDetailResponse,
        start_date: date | None,
        end_date: date | None,
        focus_goal: str | None,
    ) -> StrategyAnalysisContext:
        if start_date is not None and end_date is not None and start_date > end_date:
            raise AppException(
                code="INVALID_DATE_RANGE",
                message="start_date cannot be later than end_date.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

        overview = await IntelligenceService().get_overview(
            db,
            owner_user_id=owner_user_id,
            creator_id=profile.id,
            source_type=profile.provenance.source_type,
            start_date=start_date,
            end_date=end_date,
        )
        audience_items: list[AudienceInsightItem] = []
        if profile.provenance.source_type != "public_research":
            audience_resp = await AudienceService().list_audience_insights(
                db,
                owner_user_id=owner_user_id,
                creator_id=profile.id,
                page=1,
                page_size=10,
                source_type=profile.provenance.source_type,
            )
            audience_items = audience_resp.items

        return StrategyAnalysisContext(
            profile=profile,
            overview=overview,
            audience_insights=audience_items,
            focus_goal=focus_goal,
        )

    async def _resolve_strategy_version(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        strategy_id: uuid.UUID | None = None,
        creator_id: uuid.UUID | None = None,
        source_type: ProvenanceSource | None = None,
        version_number: int | None = None,
    ) -> GrowthStrategyVersion:
        repo = GrowthStrategyRepository(db)
        strategy: GrowthStrategy | None
        if strategy_id is not None:
            strategy = await repo.get_strategy_by_id(
                owner_user_id=owner_user_id,
                strategy_id=strategy_id,
            )
        else:
            resolved_profile_id = creator_id
            if creator_id is not None:
                profile = await self._resolve_profile(
                    db,
                    owner_user_id=owner_user_id,
                    creator_id=creator_id,
                    source_type=source_type,
                )
                resolved_profile_id = profile.id
            strategy = await repo.get_latest_strategy_for_owner(
                owner_user_id=owner_user_id,
                creator_profile_id=resolved_profile_id,
                source_type=source_type,
            )

        if strategy is None:
            raise AppException(
                code="GROWTH_STRATEGY_NOT_FOUND",
                message="No growth strategy was found for this profile.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        version = await repo.get_strategy_version(
            owner_user_id=owner_user_id,
            strategy_id=strategy.id,
            version_number=version_number,
        )
        if version is None:
            raise AppException(
                code="GROWTH_STRATEGY_VERSION_NOT_FOUND",
                message="Requested growth strategy version was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return version

    async def generate_strategy(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: GenerateGrowthStrategyRequest,
    ) -> GrowthStrategyResponse:
        """Analyze creator intelligence and persist a new versioned AI growth strategy."""
        profile = await self._resolve_profile(
            db,
            owner_user_id=owner_user_id,
            creator_id=payload.creator_id,
            source_type=payload.source_type,
        )
        ctx = await self._build_analysis_context(
            db,
            owner_user_id=owner_user_id,
            profile=profile,
            start_date=payload.start_date,
            end_date=payload.end_date,
            focus_goal=payload.focus_goal,
        )
        bundle = await generate_strategy_bundle(
            ctx,
            settings=self._settings,
            ai_provider=self._resolve_provider(),
            idea_count=payload.idea_count,
        )
        period_start = (
            datetime.combine(payload.start_date, time.min, tzinfo=UTC)
            if payload.start_date is not None
            else None
        )
        period_end = (
            datetime.combine(payload.end_date, time.max, tzinfo=UTC)
            if payload.end_date is not None
            else None
        )
        repo = GrowthStrategyRepository(db)
        version = await repo.persist_strategy_version(
            owner_user_id=owner_user_id,
            creator_profile_id=profile.id,
            source_type=profile.provenance.source_type,
            source_id=profile.provenance.source_id,
            analysis_period_start=period_start,
            analysis_period_end=period_end,
            sample_size=ctx.overview.explainability.sample_size_total,
            confidence_level=ctx.overview.explainability.confidence_level,
            coverage_ratio=ctx.overview.explainability.coverage_ratio,
            bundle=bundle,
        )
        return _serialize_strategy_version(version)

    async def get_latest_strategy(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None = None,
        source_type: ProvenanceSource | None = None,
    ) -> GrowthStrategyResponse:
        """Retrieve latest growth strategy version for owner's profile."""
        version = await self._resolve_strategy_version(
            db,
            owner_user_id=owner_user_id,
            creator_id=creator_id,
            source_type=source_type,
        )
        return _serialize_strategy_version(version)

    async def get_strategy_by_id(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        strategy_id: uuid.UUID,
        version_number: int | None = None,
    ) -> GrowthStrategyResponse:
        """Retrieve a specific strategy and optional historical version owned by caller."""
        version = await self._resolve_strategy_version(
            db,
            owner_user_id=owner_user_id,
            strategy_id=strategy_id,
            version_number=version_number,
        )
        return _serialize_strategy_version(version)

    async def list_recommendations(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        strategy_id: uuid.UUID | None = None,
        creator_id: uuid.UUID | None = None,
        source_type: ProvenanceSource | None = None,
        category: RecommendationCategory | None = None,
        priority: PriorityLevel | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> RecommendationsListResponse:
        """Return paginated, filtered recommendations from latest or specified strategy."""
        version = await self._resolve_strategy_version(
            db,
            owner_user_id=owner_user_id,
            strategy_id=strategy_id,
            creator_id=creator_id,
            source_type=source_type,
        )
        repo = GrowthStrategyRepository(db)
        rows, total = await repo.list_recommendations_paginated(
            owner_user_id=owner_user_id,
            strategy_version_id=version.id,
            category=category,
            priority=priority,
            page=page,
            page_size=page_size,
        )
        provenance = _provenance_from_strategy(
            version.strategy,
            fallback_collected_at=version.created_at,
        )
        return RecommendationsListResponse(
            strategy_id=version.strategy_id,
            version_id=version.id,
            creator_profile_id=version.creator_profile_id,
            items=[_serialize_recommendation(row) for row in rows],
            pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total),
            provenance=provenance,
        )

    async def list_content_ideas(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None = None,
        source_type: ProvenanceSource | None = None,
        format_type: ContentIdeaFormat | None = None,
        content_category: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> ContentIdeasListResponse:
        """Return paginated personalized content ideas for the caller's profile."""
        profile = await self._resolve_profile(
            db,
            owner_user_id=owner_user_id,
            creator_id=creator_id,
            source_type=source_type,
        )
        repo = GrowthStrategyRepository(db)
        rows, total = await repo.list_content_ideas_paginated(
            owner_user_id=owner_user_id,
            creator_profile_id=profile.id,
            format_type=format_type,
            content_category=content_category,
            page=page,
            page_size=page_size,
        )
        return ContentIdeasListResponse(
            creator_profile_id=profile.id,
            items=[_serialize_content_idea(row) for row in rows],
            pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total),
            provenance=profile.provenance,
        )

    async def generate_more_content_ideas(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: GenerateContentIdeasRequest,
    ) -> ContentIdeasListResponse:
        """Generate and persist fresh personalized Reel/Carousel/Post ideas for profile."""
        profile = await self._resolve_profile(
            db,
            owner_user_id=owner_user_id,
            creator_id=payload.creator_id,
            source_type=payload.source_type,
        )
        ctx = await self._build_analysis_context(
            db,
            owner_user_id=owner_user_id,
            profile=profile,
            start_date=None,
            end_date=None,
            focus_goal=payload.focus_topic,
        )
        ideas, generation_mode, provider_name, _model_name, _fallback_reason = (
            await generate_content_ideas(
                ctx,
                provider=self._resolve_provider(),
                count=payload.count,
                focus_topic=payload.focus_topic,
                format_preference=payload.format_preference,
            )
        )
        repo = GrowthStrategyRepository(db)
        existing_strategy = await repo.get_strategy_for_profile_and_source(
            owner_user_id=owner_user_id,
            creator_profile_id=profile.id,
            source_type=profile.provenance.source_type,
        )
        latest_version_id: uuid.UUID | None = None
        if existing_strategy is not None:
            latest_ver = await repo.get_strategy_version(
                owner_user_id=owner_user_id,
                strategy_id=existing_strategy.id,
            )
            if latest_ver is not None:
                latest_version_id = latest_ver.id

        rows = await repo.persist_standalone_content_ideas(
            owner_user_id=owner_user_id,
            creator_profile_id=profile.id,
            strategy_version_id=latest_version_id,
            source_type=profile.provenance.source_type,
            generation_mode=generation_mode,
            ai_provider=provider_name,
            ideas=list(ideas),
        )
        return ContentIdeasListResponse(
            creator_profile_id=profile.id,
            items=[_serialize_content_idea(row) for row in rows],
            pagination=build_pagination_meta(
                page=1,
                page_size=len(rows) or 1,
                total_items=len(rows),
            ),
            provenance=profile.provenance,
        )

    async def get_action_plans(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        strategy_id: uuid.UUID | None = None,
        creator_id: uuid.UUID | None = None,
        source_type: ProvenanceSource | None = None,
        plan_horizon: PlanHorizon | None = None,
    ) -> ActionPlanBundleResponse:
        """Retrieve active 7-day and/or 30-day action plans with trackable tasks."""
        version = await self._resolve_strategy_version(
            db,
            owner_user_id=owner_user_id,
            strategy_id=strategy_id,
            creator_id=creator_id,
            source_type=source_type,
        )
        repo = GrowthStrategyRepository(db)
        plans = await repo.list_action_plans_for_version(
            owner_user_id=owner_user_id,
            strategy_version_id=version.id,
            plan_horizon=plan_horizon,
        )
        provenance = _provenance_from_strategy(
            version.strategy,
            fallback_collected_at=version.created_at,
        )
        return ActionPlanBundleResponse(
            strategy_id=version.strategy_id,
            version_id=version.id,
            creator_profile_id=version.creator_profile_id,
            plans=[_serialize_action_plan(plan, provenance=provenance) for plan in plans],
            provenance=provenance,
        )

    async def update_task_status(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        task_id: uuid.UUID,
        payload: TaskStatus,
    ) -> ActionPlanTaskResponse:
        """Update status (pending, in_progress, completed, skipped) of an owned task."""
        repo = GrowthStrategyRepository(db)
        task = await repo.get_task_for_owner(
            owner_user_id=owner_user_id,
            task_id=task_id,
        )
        if task is None:
            raise AppException(
                code="ACTION_TASK_NOT_FOUND",
                message="Action plan task was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        updated = await repo.update_task_status(task=task, new_status=payload)
        return _serialize_task(updated)

    async def submit_recommendation_feedback(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        recommendation_id: uuid.UUID,
        payload: RecommendationFeedbackRequest,
    ) -> GrowthRecommendationResponse:
        """Record or update creator feedback on a specific recommendation."""
        repo = GrowthStrategyRepository(db)
        rec = await repo.get_recommendation_for_owner(
            owner_user_id=owner_user_id,
            recommendation_id=recommendation_id,
        )
        if rec is None:
            raise AppException(
                code="GROWTH_RECOMMENDATION_NOT_FOUND",
                message="Growth recommendation was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        await repo.upsert_recommendation_feedback(
            owner_user_id=owner_user_id,
            recommendation_id=recommendation_id,
            helpful=payload.helpful,
            feedback_status=payload.status,
            comment=payload.comment,
        )
        await db.refresh(rec, attribute_names=["feedback_entries"])
        return _serialize_recommendation(rec)
