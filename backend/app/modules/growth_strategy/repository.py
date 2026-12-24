"""Repository layer for tenant-isolated AI Growth Strategy persistence and queries."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import cast

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.growth_strategy.engine.strategy_generator import SynthesizedStrategyBundle
from app.modules.growth_strategy.models import (
    ActionPlan,
    ActionPlanTask,
    GeneratedContentIdea,
    GrowthRecommendation,
    GrowthStrategy,
    GrowthStrategyVersion,
    RecommendationFeedback,
)
from app.modules.growth_strategy.schemas import (
    ContentIdeaFormat,
    FeedbackStatus,
    PlanHorizon,
    PriorityLevel,
    RecommendationCategory,
    TaskStatus,
)


class GrowthStrategyRepository:
    """Owner-scoped database access for growth strategies, recommendations, ideas, and plans."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_strategy_for_profile_and_source(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID,
        source_type: str,
        for_update: bool = False,
    ) -> GrowthStrategy | None:
        """Fetch top-level strategy thread for a specific owner, profile, and source."""
        stmt = select(GrowthStrategy).where(
            GrowthStrategy.owner_user_id == owner_user_id,
            GrowthStrategy.creator_profile_id == creator_profile_id,
            GrowthStrategy.source_type == source_type,
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_strategy_by_id(
        self,
        *,
        owner_user_id: uuid.UUID,
        strategy_id: uuid.UUID,
    ) -> GrowthStrategy | None:
        """Fetch strategy thread by ID strictly owned by caller."""
        stmt = (
            select(GrowthStrategy)
            .options(
                selectinload(GrowthStrategy.creator_profile),
                selectinload(GrowthStrategy.data_source),
            )
            .where(
                GrowthStrategy.id == strategy_id,
                GrowthStrategy.owner_user_id == owner_user_id,
            )
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_latest_strategy_for_owner(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID | None = None,
        source_type: str | None = None,
    ) -> GrowthStrategy | None:
        """Fetch the most recently updated strategy matching optional profile/source filters."""
        stmt = (
            select(GrowthStrategy)
            .options(
                selectinload(GrowthStrategy.creator_profile),
                selectinload(GrowthStrategy.data_source),
            )
            .where(GrowthStrategy.owner_user_id == owner_user_id)
        )
        if creator_profile_id is not None:
            stmt = stmt.where(GrowthStrategy.creator_profile_id == creator_profile_id)
        if source_type is not None:
            stmt = stmt.where(GrowthStrategy.source_type == source_type)
        stmt = stmt.order_by(
            GrowthStrategy.updated_at.desc(),
            GrowthStrategy.created_at.desc(),
        ).limit(1)
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_strategy_version(
        self,
        *,
        owner_user_id: uuid.UUID,
        strategy_id: uuid.UUID,
        version_number: int | None = None,
    ) -> GrowthStrategyVersion | None:
        """Fetch a strategy version (latest when version_number is None) with full child graphs."""
        stmt = (
            select(GrowthStrategyVersion)
            .execution_options(populate_existing=True)
            .options(
                selectinload(GrowthStrategyVersion.strategy).selectinload(
                    GrowthStrategy.creator_profile
                ),
                selectinload(GrowthStrategyVersion.strategy).selectinload(
                    GrowthStrategy.data_source
                ),
                selectinload(GrowthStrategyVersion.recommendations).selectinload(
                    GrowthRecommendation.feedback_entries
                ),
                selectinload(GrowthStrategyVersion.content_ideas),
                selectinload(GrowthStrategyVersion.action_plans).selectinload(ActionPlan.tasks),
            )
            .where(
                GrowthStrategyVersion.owner_user_id == owner_user_id,
                GrowthStrategyVersion.strategy_id == strategy_id,
            )
        )
        if version_number is not None:
            stmt = stmt.where(GrowthStrategyVersion.version_number == version_number)
        else:
            stmt = stmt.order_by(GrowthStrategyVersion.version_number.desc()).limit(1)
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def persist_strategy_version(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID,
        source_type: str,
        source_id: uuid.UUID,
        analysis_period_start: datetime | None,
        analysis_period_end: datetime | None,
        sample_size: int,
        confidence_level: str,
        coverage_ratio: float,
        bundle: SynthesizedStrategyBundle,
    ) -> GrowthStrategyVersion:
        """Persist a new immutable strategy version, recommendations, plans, tasks, and ideas."""
        strategy = await self.get_strategy_for_profile_and_source(
            owner_user_id=owner_user_id,
            creator_profile_id=creator_profile_id,
            source_type=source_type,
            for_update=True,
        )
        if strategy is None:
            next_version = 1
            strategy = GrowthStrategy(
                owner_user_id=owner_user_id,
                creator_profile_id=creator_profile_id,
                source_type=source_type,
                source_id=source_id,
                latest_version_number=1,
                status="active",
            )
            self._db.add(strategy)
            await self._db.flush()
        else:
            next_version = strategy.latest_version_number + 1
            strategy.latest_version_number = next_version
            strategy.source_id = source_id
            strategy.status = "active"

        version = GrowthStrategyVersion(
            owner_user_id=owner_user_id,
            strategy_id=strategy.id,
            creator_profile_id=creator_profile_id,
            version_number=next_version,
            generation_mode=bundle.generation_mode,
            ai_provider=bundle.ai_provider,
            ai_model=bundle.ai_model,
            fallback_reason=bundle.fallback_reason,
            source_type=source_type,
            source_id=source_id,
            analysis_period_start=analysis_period_start,
            analysis_period_end=analysis_period_end,
            sample_size=sample_size,
            confidence_level=confidence_level,
            coverage_ratio=Decimal(f"{coverage_ratio:.4f}"),
            summary_json=bundle.narrative.model_dump(mode="json"),
        )
        self._db.add(version)
        await self._db.flush()

        for rec in bundle.recommendations:
            self._db.add(
                GrowthRecommendation(
                    owner_user_id=owner_user_id,
                    strategy_version_id=version.id,
                    creator_profile_id=creator_profile_id,
                    category=rec.category,
                    title=rec.title,
                    priority=rec.priority,
                    priority_score=Decimal(f"{rec.priority_score:.2f}"),
                    impact_level=rec.impact_level,
                    effort_level=rec.effort_level,
                    confidence_level=rec.confidence_level,
                    evidence_json=[e.model_dump(mode="json") for e in rec.evidence],
                    reasoning=rec.reasoning,
                    expected_direction=rec.expected_direction,
                    required_action=rec.required_action,
                    measurement_method=rec.measurement_method,
                    source_type=source_type,
                )
            )

        for plan_draft in (bundle.action_plan_7_day, bundle.action_plan_30_day):
            plan = ActionPlan(
                owner_user_id=owner_user_id,
                strategy_version_id=version.id,
                creator_profile_id=creator_profile_id,
                plan_horizon=plan_draft.plan_horizon,
                title=plan_draft.title,
                summary=plan_draft.summary,
                target_kpis_json=[k.model_dump(mode="json") for k in plan_draft.target_kpis],
                roadmap_phases_json=[p.model_dump(mode="json") for p in plan_draft.roadmap_phases],
                source_type=source_type,
            )
            self._db.add(plan)
            await self._db.flush()

            for task_draft in plan_draft.tasks:
                self._db.add(
                    ActionPlanTask(
                        owner_user_id=owner_user_id,
                        action_plan_id=plan.id,
                        day_number=task_draft.day_number,
                        week_number=task_draft.week_number,
                        title=task_draft.title,
                        description=task_draft.description,
                        priority=task_draft.priority,
                        estimated_effort_minutes=task_draft.estimated_effort_minutes,
                        status="pending",
                        expected_outcome=task_draft.expected_outcome,
                        completed_at=None,
                    )
                )

        for idea in bundle.content_ideas:
            self._db.add(
                GeneratedContentIdea(
                    owner_user_id=owner_user_id,
                    strategy_version_id=version.id,
                    creator_profile_id=creator_profile_id,
                    title=idea.title,
                    format_type=idea.format_type,
                    opening_hook=idea.opening_hook,
                    video_outline_json=list(idea.video_outline),
                    caption_draft=idea.caption_draft,
                    cta_suggestion=idea.cta_suggestion,
                    content_category=idea.content_category,
                    intended_audience=idea.intended_audience,
                    content_objective=idea.content_objective,
                    supporting_evidence=idea.supporting_evidence,
                    generation_mode=bundle.generation_mode,
                    ai_provider=bundle.ai_provider,
                    source_type=source_type,
                )
            )

        await self._db.flush()
        loaded = await self.get_strategy_version(
            owner_user_id=owner_user_id,
            strategy_id=strategy.id,
            version_number=version.version_number,
        )
        assert loaded is not None
        return loaded

    async def persist_standalone_content_ideas(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID,
        strategy_version_id: uuid.UUID | None,
        source_type: str,
        generation_mode: str,
        ai_provider: str,
        ideas: list[object],
    ) -> list[GeneratedContentIdea]:
        """Persist standalone or supplementary generated content ideas for a profile."""
        from app.modules.growth_strategy.schemas import AIContentIdeaDraft

        created: list[GeneratedContentIdea] = []
        for item in ideas:
            draft = cast(AIContentIdeaDraft, item)
            row = GeneratedContentIdea(
                owner_user_id=owner_user_id,
                strategy_version_id=strategy_version_id,
                creator_profile_id=creator_profile_id,
                title=draft.title,
                format_type=draft.format_type,
                opening_hook=draft.opening_hook,
                video_outline_json=list(draft.video_outline),
                caption_draft=draft.caption_draft,
                cta_suggestion=draft.cta_suggestion,
                content_category=draft.content_category,
                intended_audience=draft.intended_audience,
                content_objective=draft.content_objective,
                supporting_evidence=draft.supporting_evidence,
                generation_mode=generation_mode,
                ai_provider=ai_provider,
                source_type=source_type,
            )
            self._db.add(row)
            created.append(row)
        await self._db.flush()
        for row in created:
            await self._db.refresh(row)
        return created

    async def list_recommendations_paginated(
        self,
        *,
        owner_user_id: uuid.UUID,
        strategy_version_id: uuid.UUID,
        category: RecommendationCategory | None = None,
        priority: PriorityLevel | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[GrowthRecommendation], int]:
        """Return paginated owner-scoped recommendations ordered by priority_score desc."""
        filters = [
            GrowthRecommendation.owner_user_id == owner_user_id,
            GrowthRecommendation.strategy_version_id == strategy_version_id,
        ]
        if category is not None:
            filters.append(GrowthRecommendation.category == category)
        if priority is not None:
            filters.append(GrowthRecommendation.priority == priority)

        count_stmt = select(func.count(GrowthRecommendation.id)).where(*filters)
        total = int((await self._db.execute(count_stmt)).scalar_one())

        stmt = (
            select(GrowthRecommendation)
            .execution_options(populate_existing=True)
            .options(selectinload(GrowthRecommendation.feedback_entries))
            .where(*filters)
            .order_by(
                GrowthRecommendation.priority_score.desc(),
                GrowthRecommendation.created_at.asc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = list((await self._db.execute(stmt)).scalars().all())
        return rows, total

    async def list_content_ideas_paginated(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID,
        format_type: ContentIdeaFormat | None = None,
        content_category: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[GeneratedContentIdea], int]:
        """Return paginated generated content ideas scoped to owner and creator profile."""
        filters = [
            GeneratedContentIdea.owner_user_id == owner_user_id,
            GeneratedContentIdea.creator_profile_id == creator_profile_id,
        ]
        if format_type is not None:
            filters.append(GeneratedContentIdea.format_type == format_type)
        if content_category is not None:
            filters.append(
                func.lower(GeneratedContentIdea.content_category) == content_category.lower()
            )

        count_stmt = select(func.count(GeneratedContentIdea.id)).where(*filters)
        total = int((await self._db.execute(count_stmt)).scalar_one())

        stmt = (
            select(GeneratedContentIdea)
            .where(*filters)
            .order_by(GeneratedContentIdea.created_at.desc(), GeneratedContentIdea.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = list((await self._db.execute(stmt)).scalars().all())
        return rows, total

    async def list_action_plans_for_version(
        self,
        *,
        owner_user_id: uuid.UUID,
        strategy_version_id: uuid.UUID,
        plan_horizon: PlanHorizon | None = None,
    ) -> list[ActionPlan]:
        """Return 7-day / 30-day action plans with tasks for a strategy version."""
        filters = [
            ActionPlan.owner_user_id == owner_user_id,
            ActionPlan.strategy_version_id == strategy_version_id,
        ]
        if plan_horizon is not None:
            filters.append(ActionPlan.plan_horizon == plan_horizon)
        stmt = (
            select(ActionPlan)
            .options(selectinload(ActionPlan.tasks))
            .where(*filters)
            .order_by(ActionPlan.plan_horizon.asc())
        )
        return list((await self._db.execute(stmt)).scalars().all())

    async def get_task_for_owner(
        self,
        *,
        owner_user_id: uuid.UUID,
        task_id: uuid.UUID,
    ) -> ActionPlanTask | None:
        """Fetch an action plan task strictly owned by caller."""
        stmt = (
            select(ActionPlanTask)
            .options(selectinload(ActionPlanTask.action_plan))
            .where(
                ActionPlanTask.id == task_id,
                ActionPlanTask.owner_user_id == owner_user_id,
            )
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def update_task_status(
        self,
        *,
        task: ActionPlanTask,
        new_status: TaskStatus,
    ) -> ActionPlanTask:
        """Update task status and completion timestamp deterministically."""
        task.status = new_status
        if new_status == "completed":
            task.completed_at = datetime.now(UTC)
        else:
            task.completed_at = None
        await self._db.flush()
        await self._db.refresh(task)
        return task

    async def get_recommendation_for_owner(
        self,
        *,
        owner_user_id: uuid.UUID,
        recommendation_id: uuid.UUID,
    ) -> GrowthRecommendation | None:
        """Fetch a recommendation strictly owned by caller."""
        stmt = (
            select(GrowthRecommendation)
            .execution_options(populate_existing=True)
            .options(selectinload(GrowthRecommendation.feedback_entries))
            .where(
                GrowthRecommendation.id == recommendation_id,
                GrowthRecommendation.owner_user_id == owner_user_id,
            )
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def upsert_recommendation_feedback(
        self,
        *,
        owner_user_id: uuid.UUID,
        recommendation_id: uuid.UUID,
        helpful: bool,
        feedback_status: FeedbackStatus,
        comment: str | None,
    ) -> RecommendationFeedback:
        """Create or update owner feedback on a recommendation."""
        stmt = select(RecommendationFeedback).where(
            RecommendationFeedback.owner_user_id == owner_user_id,
            RecommendationFeedback.recommendation_id == recommendation_id,
        )
        existing = (await self._db.execute(stmt)).scalar_one_or_none()
        if existing is not None:
            existing.helpful = helpful
            existing.status = feedback_status
            existing.comment = comment
            await self._db.flush()
            await self._db.refresh(existing)
            return existing

        entry = RecommendationFeedback(
            owner_user_id=owner_user_id,
            recommendation_id=recommendation_id,
            helpful=helpful,
            status=feedback_status,
            comment=comment,
        )
        self._db.add(entry)
        await self._db.flush()
        await self._db.refresh(entry)
        return entry
