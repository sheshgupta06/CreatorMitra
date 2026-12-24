"""Service layer for AudienceInsights retrieval with permission & provenance guards."""

import uuid
from typing import cast

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.modules.audience.models import AudienceInsights
from app.modules.audience.repository import AudienceRepository
from app.modules.audience.schemas import (
    AudienceInsightItem,
    AudienceInsightsListResponse,
    AvailabilityStatus,
    BreakdownType,
)
from app.modules.creators.repository import CreatorRepository
from app.schemas.common import (
    ProvenanceSource,
    build_pagination_meta,
    build_provenance_metadata,
)


def _serialize_audience_item(item: AudienceInsights) -> AudienceInsightItem:
    return AudienceInsightItem(
        id=item.id,
        creator_profile_id=item.creator_profile_id,
        social_account_id=item.social_account_id,
        metric_name=item.metric_name,
        breakdown_type=cast(BreakdownType, item.breakdown_type),
        breakdown_json=dict(item.breakdown_json),
        availability_status=cast(AvailabilityStatus, item.availability_status),
        period=item.period,
        provenance=build_provenance_metadata(
            source_type=item.source_type,
            source_id=item.source_id,
            external_source_ref=item.external_source_ref,
            collected_at=item.collected_at,
            license_reference=item.license_reference,
            data_freshness=item.data_freshness,
        ),
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


class AudienceService:
    """Enforces tenant isolation and blocks public_research from private demographics."""

    async def list_audience_insights(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        breakdown_type: BreakdownType | None = None,
        metric_name: str | None = None,
        period: str | None = None,
        source_type: ProvenanceSource | None = None,
    ) -> AudienceInsightsListResponse:
        """Retrieve owner-scoped AudienceInsights blocking public_research demographics."""
        if source_type == "public_research":
            raise AppException(
                code="PROVENANCE_ISOLATION_VIOLATION",
                message="Public research datasets cannot supply private audience demographics.",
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
        if effective_source == "public_research":
            raise AppException(
                code="PROVENANCE_ISOLATION_VIOLATION",
                message="Audience insights are unavailable for public_research profiles.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        if effective_source != profile.source_type:
            raise AppException(
                code="PROVENANCE_ISOLATION_VIOLATION",
                message=(
                    f"Requested source_type '{effective_source}' cannot be mixed with "
                    f"profile provenance '{profile.source_type}'."
                ),
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

        repo = AudienceRepository(db)
        items, total = await repo.list_for_creator_paginated(
            owner_user_id=owner_user_id,
            creator_profile_id=profile.id,
            source_type=effective_source,
            page=page,
            page_size=page_size,
            breakdown_type=breakdown_type,
            metric_name=metric_name,
            period=period,
        )
        return AudienceInsightsListResponse(
            creator_profile_id=profile.id,
            source_type=effective_source,
            items=[_serialize_audience_item(row) for row in items],
            pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total),
        )
