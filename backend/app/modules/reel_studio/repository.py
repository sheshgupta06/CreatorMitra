"""Owner-scoped PostgreSQL repository for AI Reel Studio models & Content Library."""

import uuid
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.reel_studio.models import (
    ContentGenerationJob,
    CreatorBrandVoice,
    GeneratedContentAsset,
    ReelContentVersion,
    ReelProject,
)
from app.modules.reel_studio.schemas import (
    AssetType,
    BrandVoiceProfilePayload,
    ProjectContentType,
    ProjectStatus,
    StudioDashboardStats,
)


class ReelStudioRepository:
    """Tenant-isolated persistence operations enforcing owner_user_id + RLS."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_brand_voice(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID,
    ) -> CreatorBrandVoice | None:
        """Fetch saved brand voice profile for (owner_user_id, creator_profile_id)."""
        stmt = (
            select(CreatorBrandVoice)
            .execution_options(populate_existing=True)
            .where(
                CreatorBrandVoice.owner_user_id == owner_user_id,
                CreatorBrandVoice.creator_profile_id == creator_profile_id,
            )
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def upsert_brand_voice(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID,
        payload: BrandVoiceProfilePayload,
    ) -> CreatorBrandVoice:
        """Create or update creator's brand voice preferences atomically."""
        existing = await self.get_brand_voice(
            owner_user_id=owner_user_id,
            creator_profile_id=creator_profile_id,
        )
        if existing is not None:
            existing.brand_personality = payload.brand_personality.strip()
            existing.preferred_tone = payload.preferred_tone.strip()
            existing.language_preference = payload.language_preference
            existing.audience_type = payload.audience_type.strip()
            existing.words_to_use_json = list(payload.words_to_use)
            existing.words_to_avoid_json = list(payload.words_to_avoid)
            existing.writing_style = payload.writing_style.strip()
            await self._db.flush()
            await self._db.refresh(existing)
            return existing

        row = CreatorBrandVoice(
            owner_user_id=owner_user_id,
            creator_profile_id=creator_profile_id,
            brand_personality=payload.brand_personality.strip(),
            preferred_tone=payload.preferred_tone.strip(),
            language_preference=payload.language_preference,
            audience_type=payload.audience_type.strip(),
            words_to_use_json=list(payload.words_to_use),
            words_to_avoid_json=list(payload.words_to_avoid),
            writing_style=payload.writing_style.strip(),
        )
        self._db.add(row)
        await self._db.flush()
        await self._db.refresh(row)
        return row

    async def get_project_by_id(
        self,
        *,
        owner_user_id: uuid.UUID,
        project_id: uuid.UUID,
    ) -> ReelProject | None:
        """Fetch a single ReelProject with version snapshots strictly owned by caller."""
        stmt = (
            select(ReelProject)
            .execution_options(populate_existing=True)
            .options(
                selectinload(ReelProject.versions),
                selectinload(ReelProject.assets),
            )
            .where(
                ReelProject.id == project_id,
                ReelProject.owner_user_id == owner_user_id,
            )
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def create_project_with_version(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID | None,
        source_type: str | None,
        title: str,
        topic: str,
        content_category: str,
        content_type: ProjectContentType,
        status_value: ProjectStatus,
        target_audience: str,
        content_objective: str,
        duration_seconds: int,
        language: str,
        tone: str,
        content_format: str,
        cta_preference: str,
        brief_json: dict[str, Any],
        content_json: dict[str, Any],
        generation_mode: str,
        ai_provider: str,
        ai_model: str | None,
        fallback_reason: str | None,
        change_note: str | None,
    ) -> ReelProject:
        """Create a new ReelProject along with initial Version 1 snapshot."""
        project = ReelProject(
            owner_user_id=owner_user_id,
            creator_profile_id=creator_profile_id,
            source_type=source_type,
            title=title[:220],
            topic=topic[:220],
            content_category=content_category[:120],
            content_type=content_type,
            status=status_value,
            target_audience=target_audience[:220],
            content_objective=content_objective[:220],
            duration_seconds=duration_seconds,
            language=language,
            tone=tone[:64],
            content_format=content_format[:64],
            cta_preference=cta_preference[:200],
            brief_json=dict(brief_json),
            current_content_json=dict(content_json),
            latest_version_number=1,
            generation_mode=generation_mode,
            ai_provider=ai_provider,
            ai_model=ai_model,
            fallback_reason=fallback_reason,
        )
        self._db.add(project)
        await self._db.flush()

        version = ReelContentVersion(
            owner_user_id=owner_user_id,
            project_id=project.id,
            version_number=1,
            brief_json=dict(brief_json),
            content_json=dict(content_json),
            generation_mode=generation_mode,
            ai_provider=ai_provider,
            ai_model=ai_model,
            fallback_reason=fallback_reason,
            change_note=change_note,
        )
        self._db.add(version)
        await self._db.flush()

        loaded = await self.get_project_by_id(
            owner_user_id=owner_user_id,
            project_id=project.id,
        )
        assert loaded is not None
        return loaded

    async def update_project_with_version(
        self,
        *,
        owner_user_id: uuid.UUID,
        project_id: uuid.UUID,
        title: str | None = None,
        content_category: str | None = None,
        status_value: ProjectStatus | None = None,
        duration_seconds: int | None = None,
        language: str | None = None,
        tone: str | None = None,
        cta_preference: str | None = None,
        content_json: dict[str, Any] | None = None,
        generation_mode: str = "user_edited",
        ai_provider: str = "manual",
        ai_model: str | None = None,
        fallback_reason: str | None = None,
        change_note: str | None = None,
    ) -> ReelProject | None:
        """Update an existing project and append an immutable version when content changes."""
        stmt = (
            select(ReelProject)
            .where(
                ReelProject.id == project_id,
                ReelProject.owner_user_id == owner_user_id,
            )
            .with_for_update()
        )
        project = (await self._db.execute(stmt)).scalar_one_or_none()
        if project is None:
            return None

        if title is not None:
            project.title = title[:220]
        if content_category is not None:
            project.content_category = content_category[:120]
        if status_value is not None:
            project.status = status_value
        if duration_seconds is not None:
            project.duration_seconds = duration_seconds
        if language is not None:
            project.language = language
        if tone is not None:
            project.tone = tone[:64]
        if cta_preference is not None:
            project.cta_preference = cta_preference[:200]

        if content_json is not None:
            next_version = project.latest_version_number + 1
            project.latest_version_number = next_version
            project.current_content_json = dict(content_json)
            project.generation_mode = generation_mode
            project.ai_provider = ai_provider
            project.ai_model = ai_model
            project.fallback_reason = fallback_reason
            self._db.add(
                ReelContentVersion(
                    owner_user_id=owner_user_id,
                    project_id=project.id,
                    version_number=next_version,
                    brief_json=dict(project.brief_json),
                    content_json=dict(content_json),
                    generation_mode=generation_mode,
                    ai_provider=ai_provider,
                    ai_model=ai_model,
                    fallback_reason=fallback_reason,
                    change_note=change_note,
                )
            )

        await self._db.flush()
        return await self.get_project_by_id(
            owner_user_id=owner_user_id,
            project_id=project.id,
        )

    async def delete_project(self, *, project: ReelProject) -> None:
        """Delete an owned project and cascade-delete its versions and linked assets."""
        await self._db.delete(project)
        await self._db.flush()

    async def list_projects_paginated(
        self,
        *,
        owner_user_id: uuid.UUID,
        search: str | None = None,
        content_type: ProjectContentType | None = None,
        content_category: str | None = None,
        status_value: ProjectStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[ReelProject], int]:
        """Search and filter Content Library projects strictly owned by caller."""
        filters: list[Any] = [ReelProject.owner_user_id == owner_user_id]
        if content_type is not None:
            filters.append(ReelProject.content_type == content_type)
        if content_category is not None and content_category.strip():
            filters.append(
                func.lower(ReelProject.content_category) == content_category.strip().lower()
            )
        if status_value is not None:
            filters.append(ReelProject.status == status_value)
        if search is not None and search.strip():
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    ReelProject.title.ilike(pattern),
                    ReelProject.topic.ilike(pattern),
                    ReelProject.content_category.ilike(pattern),
                )
            )

        count_stmt = select(func.count(ReelProject.id)).where(*filters)
        total = int((await self._db.execute(count_stmt)).scalar_one())
        stmt = (
            select(ReelProject)
            .where(*filters)
            .order_by(ReelProject.updated_at.desc(), ReelProject.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = list((await self._db.execute(stmt)).scalars().all())
        return rows, total

    async def get_dashboard_stats(self, *, owner_user_id: uuid.UUID) -> StudioDashboardStats:
        """Compute live owner-scoped counts for projects, drafts, saved ideas & assets."""
        proj_rows = (
            await self._db.execute(
                select(ReelProject.status, ReelProject.content_type).where(
                    ReelProject.owner_user_id == owner_user_id
                )
            )
        ).all()
        total_projects = len(proj_rows)
        draft_count = sum(1 for st, _ct in proj_rows if st == "draft")
        saved_count = sum(1 for st, _ct in proj_rows if st == "saved")
        archived_count = sum(1 for st, _ct in proj_rows if st == "archived")
        saved_ideas_count = int(
            (
                await self._db.execute(
                    select(func.count(GeneratedContentAsset.id)).where(
                        GeneratedContentAsset.owner_user_id == owner_user_id,
                        GeneratedContentAsset.asset_type == "idea",
                        GeneratedContentAsset.status != "archived",
                    )
                )
            ).scalar_one()
        )
        total_assets_count = int(
            (
                await self._db.execute(
                    select(func.count(GeneratedContentAsset.id)).where(
                        GeneratedContentAsset.owner_user_id == owner_user_id
                    )
                )
            ).scalar_one()
        )
        return StudioDashboardStats(
            total_projects=total_projects,
            draft_count=draft_count,
            saved_count=saved_count,
            archived_count=archived_count,
            saved_ideas_count=saved_ideas_count,
            total_assets_count=total_assets_count,
        )

    async def create_asset(
        self,
        *,
        owner_user_id: uuid.UUID,
        project_id: uuid.UUID | None,
        creator_profile_id: uuid.UUID | None,
        asset_type: AssetType,
        title: str,
        topic: str,
        content_category: str,
        language: str,
        payload_json: dict[str, Any],
        generation_mode: str,
        ai_provider: str,
        ai_model: str | None,
        fallback_reason: str | None,
        status_value: ProjectStatus = "saved",
    ) -> GeneratedContentAsset:
        """Persist a granular searchable content asset."""
        asset = GeneratedContentAsset(
            owner_user_id=owner_user_id,
            project_id=project_id,
            creator_profile_id=creator_profile_id,
            asset_type=asset_type,
            title=title[:220],
            topic=topic[:220],
            content_category=content_category[:120],
            language=language,
            status=status_value,
            payload_json=dict(payload_json),
            generation_mode=generation_mode,
            ai_provider=ai_provider,
            ai_model=ai_model,
            fallback_reason=fallback_reason,
        )
        self._db.add(asset)
        await self._db.flush()
        return asset

    async def log_generation_job(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID | None,
        project_id: uuid.UUID | None,
        workflow_type: str,
        input_brief_json: dict[str, Any],
        generation_mode: str,
        ai_provider: str,
        ai_model: str | None,
        fallback_reason: str | None,
        duration_ms: int,
    ) -> ContentGenerationJob:
        """Persist auditable workflow execution metadata (never secrets)."""
        job = ContentGenerationJob(
            owner_user_id=owner_user_id,
            creator_profile_id=creator_profile_id,
            project_id=project_id,
            workflow_type=workflow_type,
            input_brief_json=dict(input_brief_json),
            status="completed",
            generation_mode=generation_mode,
            ai_provider=ai_provider,
            ai_model=ai_model,
            fallback_reason=fallback_reason,
            duration_ms=max(0, duration_ms),
        )
        self._db.add(job)
        await self._db.flush()
        return job
