"""Service layer for PerformanceHistory analytics enforcing tenant & provenance separation."""

import uuid
from datetime import date

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.modules.analytics.models import PerformanceHistory
from app.modules.analytics.repository import AnalyticsRepository
from app.modules.analytics.schemas import (
    PerformanceHistoryResponse,
    PerformanceSnapshotItem,
)
from app.modules.creators.repository import CreatorRepository
from app.schemas.common import (
    ProvenanceSource,
    build_pagination_meta,
    build_provenance_metadata,
)


def _serialize_snapshot(snap: PerformanceHistory) -> PerformanceSnapshotItem:
    is_public = snap.source_type == "public_research"
    return PerformanceSnapshotItem(
        id=snap.id,
        creator_profile_id=snap.creator_profile_id,
        media_id=snap.media_id,
        snapshot_date=snap.snapshot_date,
        followers_count=snap.followers_count,
        views=snap.views,
        reach=None if is_public else snap.reach,
        likes=snap.likes,
        comments=snap.comments,
        shares=snap.shares,
        saves=None if is_public else snap.saves,
        total_interactions=None if is_public else snap.total_interactions,
        engagement_rate_by_reach=(
            None
            if is_public or snap.engagement_rate_by_reach is None
            else float(snap.engagement_rate_by_reach)
        ),
        provenance=build_provenance_metadata(
            source_type=snap.source_type,
            source_id=snap.source_id,
            external_source_ref=snap.external_source_ref,
            collected_at=snap.collected_at,
            license_reference=snap.license_reference,
            data_freshness=snap.data_freshness,
        ),
        created_at=snap.created_at,
        updated_at=snap.updated_at,
    )


class AnalyticsService:
    """Retrieves owner-scoped creator performance history without mixing provenance sources."""

    async def get_creator_performance(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID,
        page: int = 1,
        page_size: int = 30,
        start_date: date | None = None,
        end_date: date | None = None,
        media_id: uuid.UUID | None = None,
        source_type: ProvenanceSource | None = None,
    ) -> PerformanceHistoryResponse:
        """Return paginated performance history and non-zero-padded summary."""
        if start_date is not None and end_date is not None and start_date > end_date:
            raise AppException(
                code="INVALID_DATE_RANGE",
                message="start_date must be less than or equal to end_date.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

        creator_repo = CreatorRepository(db)
        profile = await creator_repo.get_by_id_for_owner(
            creator_id=creator_id,
            owner_user_id=owner_user_id,
        )
        if profile is None:
            raise AppException(
                code="CREATOR_PROFILE_NOT_FOUND",
                message="Creator profile was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        effective_source = source_type or profile.source_type
        if effective_source != profile.source_type:
            raise AppException(
                code="PROVENANCE_ISOLATION_VIOLATION",
                message=(
                    f"Requested source_type '{effective_source}' cannot be mixed with "
                    f"profile provenance '{profile.source_type}'."
                ),
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

        repo = AnalyticsRepository(db)
        rows, total, summary = await repo.list_performance_paginated(
            owner_user_id=owner_user_id,
            creator_profile_id=profile.id,
            source_type=effective_source,
            page=page,
            page_size=page_size,
            start_date=start_date,
            end_date=end_date,
            media_id=media_id,
        )
        return PerformanceHistoryResponse(
            creator_profile_id=profile.id,
            source_type=effective_source,
            summary=summary,
            items=[_serialize_snapshot(item) for item in rows],
            pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total),
        )
