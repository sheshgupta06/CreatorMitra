"""Orchestration service transforming creator data into explainable intelligence."""

import uuid
from datetime import date

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.modules.analytics.models import PerformanceHistory
from app.modules.creators.models import CreatorProfile
from app.modules.intelligence.analyzers.categories import analyze_content_categories
from app.modules.intelligence.analyzers.common import (
    MediaAnalysisInput,
    PerformancePointInput,
    ProfileAnalysisInput,
    build_explainability,
)
from app.modules.intelligence.analyzers.content_performance import analyze_content_performance
from app.modules.intelligence.analyzers.creator_score import analyze_creator_score
from app.modules.intelligence.analyzers.engagement import analyze_engagement
from app.modules.intelligence.analyzers.growth import analyze_creator_growth
from app.modules.intelligence.analyzers.posting_patterns import analyze_posting_patterns
from app.modules.intelligence.repository import IntelligenceRepository
from app.modules.intelligence.schemas import (
    ContentCategoriesResponse,
    ContentPerformanceResponse,
    CreatorScoreResponse,
    EngagementAnalysisResponse,
    GrowthAnalysisResponse,
    IntelligenceOverviewResponse,
    PostingPatternsResponse,
)
from app.modules.media.models import CreatorMedia
from app.schemas.common import ProvenanceMetadata, ProvenanceSource, build_provenance_metadata


def _to_profile_input(profile: CreatorProfile) -> ProfileAnalysisInput:
    categories = tuple(
        (link.category.slug, link.category.name, link.is_primary)
        for link in profile.category_links
        if link.category is not None
    )
    return ProfileAnalysisInput(
        id=profile.id,
        username=profile.username,
        display_name=profile.display_name,
        followers_count=profile.followers_count,
        detected_niche=profile.detected_niche,
        detected_category=profile.detected_category,
        assigned_categories=categories,
        source_type=profile.source_type,
    )


def _to_media_inputs(rows: list[CreatorMedia], *, is_public: bool) -> list[MediaAnalysisInput]:
    inputs: list[MediaAnalysisInput] = []
    for row in rows:
        m = row.metrics
        inputs.append(
            MediaAnalysisInput(
                id=row.id,
                external_media_id=row.external_media_id,
                media_type=row.media_type,
                media_product_type=row.media_product_type,
                caption=row.caption,
                hashtags=tuple(str(tag) for tag in row.hashtags),
                published_at=row.published_at,
                views=m.views if m is not None else None,
                reach=None if (m is None or is_public) else m.reach,
                likes=m.likes if m is not None else None,
                comments=m.comments if m is not None else None,
                shares=None if (m is None or is_public) else m.shares,
                saves=None if (m is None or is_public) else m.saves,
                total_interactions=None if (m is None or is_public) else m.total_interactions,
                engagement_rate_by_reach=(
                    None
                    if (m is None or is_public or m.engagement_rate_by_reach is None)
                    else float(m.engagement_rate_by_reach)
                ),
            )
        )
    return inputs


def _to_perf_inputs(
    rows: list[PerformanceHistory], *, is_public: bool
) -> list[PerformancePointInput]:
    return [
        PerformancePointInput(
            snapshot_date=row.snapshot_date,
            followers_count=row.followers_count,
            views=row.views,
            reach=None if is_public else row.reach,
            likes=row.likes,
            comments=row.comments,
            shares=None if is_public else row.shares,
            saves=None if is_public else row.saves,
            engagement_rate_by_reach=(
                None
                if (is_public or row.engagement_rate_by_reach is None)
                else float(row.engagement_rate_by_reach)
            ),
        )
        for row in rows
    ]


class IntelligenceService:
    """Enforces ownership, date validation, and provenance separation across analyzers."""

    async def _load_context(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None,
        source_type: ProvenanceSource | None,
        start_date: date | None,
        end_date: date | None,
        include_history: bool = False,
    ) -> tuple[
        ProfileAnalysisInput,
        list[MediaAnalysisInput],
        list[PerformancePointInput],
        ProvenanceMetadata,
    ]:
        if start_date is not None and end_date is not None and start_date > end_date:
            raise AppException(
                code="INVALID_DATE_RANGE",
                message="start_date must be less than or equal to end_date.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

        repo = IntelligenceRepository(db)
        profile = await repo.resolve_profile_for_owner(
            owner_user_id=owner_user_id,
            creator_id=creator_id,
            source_type=source_type,
        )
        if profile is None:
            raise AppException(
                code="CREATOR_PROFILE_NOT_FOUND",
                message="Creator profile was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        if source_type is not None and source_type != profile.source_type:
            raise AppException(
                code="PROVENANCE_ISOLATION_VIOLATION",
                message=(
                    f"Requested source_type '{source_type}' cannot be mixed with "
                    f"profile provenance '{profile.source_type}'."
                ),
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

        is_public = profile.source_type == "public_research"
        media_rows = await repo.load_media_for_profile(
            owner_user_id=owner_user_id,
            creator_profile_id=profile.id,
            source_type=profile.source_type,
            start_date=start_date,
            end_date=end_date,
        )
        perf_rows: list[PerformanceHistory] = []
        if include_history:
            perf_rows = await repo.load_performance_history(
                owner_user_id=owner_user_id,
                creator_profile_id=profile.id,
                source_type=profile.source_type,
                start_date=start_date,
                end_date=end_date,
            )

        provenance = build_provenance_metadata(
            source_type=profile.source_type,
            source_id=profile.source_id,
            external_source_ref=profile.external_source_ref,
            collected_at=profile.collected_at,
            license_reference=profile.license_reference,
            data_freshness=profile.data_freshness,
        )
        return (
            _to_profile_input(profile),
            _to_media_inputs(media_rows, is_public=is_public),
            _to_perf_inputs(perf_rows, is_public=is_public),
            provenance,
        )

    async def get_engagement(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None = None,
        source_type: ProvenanceSource | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> EngagementAnalysisResponse:
        """Execute Engagement Analyzer cleanly for an owned profile."""
        profile, media, _, provenance = await self._load_context(
            db,
            owner_user_id=owner_user_id,
            creator_id=creator_id,
            source_type=source_type,
            start_date=start_date,
            end_date=end_date,
        )
        return analyze_engagement(profile, media, provenance=provenance)

    async def get_content_performance(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None = None,
        source_type: ProvenanceSource | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> ContentPerformanceResponse:
        """Execute Content Performance Analyzer with paginated ranked items."""
        profile, media, _, provenance = await self._load_context(
            db,
            owner_user_id=owner_user_id,
            creator_id=creator_id,
            source_type=source_type,
            start_date=start_date,
            end_date=end_date,
        )
        return analyze_content_performance(
            profile,
            media,
            provenance=provenance,
            page=page,
            page_size=page_size,
        )

    async def get_growth(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None = None,
        source_type: ProvenanceSource | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        page: int = 1,
        page_size: int = 30,
    ) -> GrowthAnalysisResponse:
        """Execute Creator Growth Analyzer over real historical snapshots and media."""
        profile, media, history, provenance = await self._load_context(
            db,
            owner_user_id=owner_user_id,
            creator_id=creator_id,
            source_type=source_type,
            start_date=start_date,
            end_date=end_date,
            include_history=True,
        )
        return analyze_creator_growth(
            profile,
            media,
            history,
            provenance=provenance,
            page=page,
            page_size=page_size,
        )

    async def get_content_categories(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None = None,
        source_type: ProvenanceSource | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> ContentCategoriesResponse:
        """Execute deterministic Content Category Intelligence."""
        profile, media, _, provenance = await self._load_context(
            db,
            owner_user_id=owner_user_id,
            creator_id=creator_id,
            source_type=source_type,
            start_date=start_date,
            end_date=end_date,
        )
        return analyze_content_categories(
            profile,
            media,
            provenance=provenance,
            page=page,
            page_size=page_size,
        )

    async def get_posting_patterns(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None = None,
        source_type: ProvenanceSource | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> PostingPatternsResponse:
        """Execute Posting Pattern Analyzer with strict timestamp & sample checks."""
        profile, media, _, provenance = await self._load_context(
            db,
            owner_user_id=owner_user_id,
            creator_id=creator_id,
            source_type=source_type,
            start_date=start_date,
            end_date=end_date,
        )
        return analyze_posting_patterns(profile, media, provenance=provenance)

    async def get_creator_score(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None = None,
        source_type: ProvenanceSource | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> CreatorScoreResponse:
        """Execute all prerequisite analyzers and return explainable Creator Intelligence Score."""
        overview = await self.get_overview(
            db,
            owner_user_id=owner_user_id,
            creator_id=creator_id,
            source_type=source_type,
            start_date=start_date,
            end_date=end_date,
        )
        return overview.creator_score

    async def get_overview(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None = None,
        source_type: ProvenanceSource | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> IntelligenceOverviewResponse:
        """Compute complete unified Creator Intelligence overview in one DB load."""
        profile, media, history, provenance = await self._load_context(
            db,
            owner_user_id=owner_user_id,
            creator_id=creator_id,
            source_type=source_type,
            start_date=start_date,
            end_date=end_date,
            include_history=True,
        )
        engagement = analyze_engagement(profile, media, provenance=provenance)
        performance = analyze_content_performance(profile, media, provenance=provenance)
        growth = analyze_creator_growth(profile, media, history, provenance=provenance)
        categories = analyze_content_categories(profile, media, provenance=provenance)
        posting_patterns = analyze_posting_patterns(profile, media, provenance=provenance)
        score = analyze_creator_score(
            profile,
            media,
            engagement=engagement,
            performance=performance,
            growth=growth,
            categories=categories,
            posting_patterns=posting_patterns,
            provenance=provenance,
        )

        overview_explainability = build_explainability(
            media=media,
            sample_size_evaluated=len(media),
            include_private_insights=profile.source_type != "public_research",
            followers_count=profile.followers_count,
            coverage_override=score.data_coverage_pct / 100.0,
            calculation_methods={
                "overview": "Deterministic composition of 6 Creator Intelligence analyzers",
            },
            extra_limitations=score.explainability.limitations,
        )

        return IntelligenceOverviewResponse(
            creator_profile_id=profile.id,
            username=profile.username,
            display_name=profile.display_name,
            followers_count=profile.followers_count,
            engagement=engagement,
            content_performance=performance,
            growth=growth,
            categories=categories,
            posting_patterns=posting_patterns,
            creator_score=score,
            provenance=provenance,
            explainability=overview_explainability,
        )
