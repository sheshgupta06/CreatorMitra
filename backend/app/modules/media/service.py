"""Service layer for CreatorMedia listing, filtering, and nullable MediaMetrics access."""

import uuid
from datetime import datetime
from typing import cast

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.modules.creators.repository import CreatorRepository
from app.modules.media.models import CreatorMedia, MediaMetrics
from app.modules.media.repository import MediaRepository
from app.modules.media.schemas import (
    CreatorMediaItem,
    CreatorMediaListResponse,
    MediaMetricsDetailResponse,
    MediaMetricsResponse,
    MediaProductType,
    MediaType,
)
from app.schemas.common import (
    ProvenanceSource,
    build_pagination_meta,
    build_provenance_metadata,
)


def _serialize_metrics(metrics: MediaMetrics) -> MediaMetricsResponse:
    """Serialize metrics faithfully, masking unverified private fields on public_research."""
    is_public = metrics.source_type == "public_research"
    return MediaMetricsResponse(
        id=metrics.id,
        media_id=metrics.media_id,
        views=metrics.views,
        reach=None if is_public else metrics.reach,
        likes=metrics.likes,
        comments=metrics.comments,
        shares=metrics.shares,
        saves=None if is_public else metrics.saves,
        total_interactions=None if is_public else metrics.total_interactions,
        engagement_rate_by_reach=(
            None
            if is_public or metrics.engagement_rate_by_reach is None
            else float(metrics.engagement_rate_by_reach)
        ),
        save_rate=(
            None if is_public or metrics.save_rate is None else float(metrics.save_rate)
        ),
        availability_notes=metrics.availability_notes,
        provenance=build_provenance_metadata(
            source_type=metrics.source_type,
            source_id=metrics.source_id,
            external_source_ref=metrics.external_source_ref,
            collected_at=metrics.collected_at,
            license_reference=metrics.license_reference,
            data_freshness=metrics.data_freshness,
        ),
        created_at=metrics.created_at,
        updated_at=metrics.updated_at,
    )


def _serialize_media(media: CreatorMedia) -> CreatorMediaItem:
    return CreatorMediaItem(
        id=media.id,
        creator_profile_id=media.creator_profile_id,
        import_job_id=media.import_job_id,
        external_media_id=media.external_media_id,
        shortcode=media.shortcode,
        dedup_key=media.dedup_key,
        media_type=cast(MediaType, media.media_type),
        media_product_type=cast(MediaProductType | None, media.media_product_type),
        caption=media.caption,
        hashtags=list(media.hashtags),
        permalink=media.permalink,
        video_duration_seconds=(
            float(media.video_duration_seconds)
            if media.video_duration_seconds is not None
            else None
        ),
        published_at=media.published_at,
        metrics=_serialize_metrics(media.metrics) if media.metrics is not None else None,
        provenance=build_provenance_metadata(
            source_type=media.source_type,
            source_id=media.source_id,
            external_source_ref=media.external_source_ref,
            collected_at=media.collected_at,
            license_reference=media.license_reference,
            data_freshness=media.data_freshness,
        ),
        created_at=media.created_at,
        updated_at=media.updated_at,
    )


class MediaService:
    """Enforces ownership, provenance isolation, and NULL metric semantics for media APIs."""

    async def list_creator_media(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        media_type: MediaType | None = None,
        media_product_type: MediaProductType | None = None,
        source_type: ProvenanceSource | None = None,
        published_after: datetime | None = None,
        published_before: datetime | None = None,
    ) -> CreatorMediaListResponse:
        """List owner-verified CreatorMedia paginated and filtered without mixing sources."""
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

        media_repo = MediaRepository(db)
        items, total = await media_repo.list_for_creator_paginated(
            owner_user_id=owner_user_id,
            creator_profile_id=profile.id,
            source_type=effective_source,
            page=page,
            page_size=page_size,
            media_type=media_type,
            media_product_type=media_product_type,
            published_after=published_after,
            published_before=published_before,
        )
        return CreatorMediaListResponse(
            creator_profile_id=profile.id,
            source_type=effective_source,
            items=[_serialize_media(item) for item in items],
            pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total),
        )

    async def get_media_metrics(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        media_id: uuid.UUID,
    ) -> MediaMetricsDetailResponse:
        """Return MediaMetrics for `media_id` strictly scoped to authenticated owner."""
        media_repo = MediaRepository(db)
        media = await media_repo.get_media_with_metrics_for_owner(
            media_id=media_id,
            owner_user_id=owner_user_id,
        )
        if media is None:
            raise AppException(
                code="MEDIA_NOT_FOUND",
                message="Creator media item was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if media.metrics is None:
            raise AppException(
                code="MEDIA_METRICS_NOT_FOUND",
                message="No metrics record exists for this media item.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return MediaMetricsDetailResponse(
            media_id=media.id,
            creator_profile_id=media.creator_profile_id,
            external_media_id=media.external_media_id,
            media_type=cast(MediaType, media.media_type),
            media_product_type=cast(MediaProductType | None, media.media_product_type),
            published_at=media.published_at,
            metrics=_serialize_metrics(media.metrics),
        )
