"""Owner-scoped repository for CreatorMedia and MediaMetrics."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.media.models import CreatorMedia, MediaMetrics


class MediaRepository:
    """Repository enforcing strict owner_user_id tenant isolation on media and metrics."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_for_creator_paginated(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID,
        source_type: str,
        page: int = 1,
        page_size: int = 20,
        media_type: str | None = None,
        media_product_type: str | None = None,
        published_after: datetime | None = None,
        published_before: datetime | None = None,
    ) -> tuple[list[CreatorMedia], int]:
        """Return paginated CreatorMedia scoped to (owner_user_id, creator_profile_id, source)."""
        conditions = [
            CreatorMedia.owner_user_id == owner_user_id,
            CreatorMedia.creator_profile_id == creator_profile_id,
            CreatorMedia.source_type == source_type,
        ]
        if media_type is not None:
            conditions.append(CreatorMedia.media_type == media_type)
        if media_product_type is not None:
            conditions.append(CreatorMedia.media_product_type == media_product_type)
        if published_after is not None:
            conditions.append(CreatorMedia.published_at >= published_after)
        if published_before is not None:
            conditions.append(CreatorMedia.published_at <= published_before)

        total = int(
            (
                await self.db.execute(select(func.count(CreatorMedia.id)).where(*conditions))
            ).scalar_one()
        )
        offset = (page - 1) * page_size
        rows = (
            await self.db.execute(
                select(CreatorMedia)
                .where(*conditions)
                .options(selectinload(CreatorMedia.metrics))
                .order_by(CreatorMedia.published_at.desc(), CreatorMedia.created_at.desc())
                .offset(offset)
                .limit(page_size)
            )
        ).scalars().all()
        return list(rows), total

    async def get_media_with_metrics_for_owner(
        self,
        *,
        media_id: uuid.UUID,
        owner_user_id: uuid.UUID,
    ) -> CreatorMedia | None:
        """Fetch a single CreatorMedia + MediaMetrics strictly owned by `owner_user_id`."""
        result = await self.db.execute(
            select(CreatorMedia)
            .where(
                CreatorMedia.id == media_id,
                CreatorMedia.owner_user_id == owner_user_id,
            )
            .options(selectinload(CreatorMedia.metrics))
        )
        return result.scalar_one_or_none()

    async def upsert_media_with_metrics(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID,
        import_job_id: uuid.UUID | None,
        source_type: str,
        source_id: uuid.UUID,
        license_reference: str,
        data_freshness: str,
        collected_at: datetime,
        dedup_key: str,
        external_media_id: str | None,
        external_source_ref: str | None,
        shortcode: str | None,
        media_type: str,
        media_product_type: str | None,
        caption: str | None,
        hashtags: list[str],
        permalink: str | None,
        video_duration_seconds: float | None,
        published_at: datetime,
        views: int | None,
        reach: int | None,
        likes: int | None,
        comments: int | None,
        shares: int | None,
        saves: int | None,
        total_interactions: int | None,
        engagement_rate_by_reach: float | None,
        save_rate: float | None,
        availability_notes: dict[str, Any] | None = None,
    ) -> CreatorMedia:
        """Upsert CreatorMedia + latest MediaMetrics preserving NULL metrics faithfully."""
        if source_type == "public_research" and any(
            v is not None for v in (reach, saves, total_interactions)
        ):
            raise ValueError("public_research cannot store private Instagram Insights metrics.")

        existing = None
        if external_media_id is not None:
            existing = (
                await self.db.execute(
                    select(CreatorMedia)
                    .where(
                        CreatorMedia.owner_user_id == owner_user_id,
                        CreatorMedia.source_type == source_type,
                        CreatorMedia.external_media_id == external_media_id,
                    )
                    .options(selectinload(CreatorMedia.metrics))
                )
            ).scalar_one_or_none()

        if existing is None:
            existing = (
                await self.db.execute(
                    select(CreatorMedia)
                    .where(
                        CreatorMedia.creator_profile_id == creator_profile_id,
                        CreatorMedia.source_type == source_type,
                        CreatorMedia.dedup_key == dedup_key,
                    )
                    .options(selectinload(CreatorMedia.metrics))
                )
            ).scalar_one_or_none()

        dur_dec = (
            Decimal(str(round(video_duration_seconds, 2)))
            if video_duration_seconds is not None
            else None
        )
        eng_dec = (
            Decimal(str(round(engagement_rate_by_reach, 4)))
            if engagement_rate_by_reach is not None
            else None
        )
        save_dec = Decimal(str(round(save_rate, 4))) if save_rate is not None else None
        notes = dict(availability_notes or {})

        if existing is not None:
            existing.import_job_id = import_job_id
            existing.source_id = source_id
            existing.license_reference = license_reference
            existing.data_freshness = data_freshness
            existing.collected_at = collected_at
            existing.external_source_ref = external_source_ref
            existing.shortcode = shortcode
            existing.media_type = media_type
            existing.media_product_type = media_product_type
            existing.caption = caption
            existing.hashtags = hashtags
            existing.permalink = permalink
            existing.video_duration_seconds = dur_dec
            existing.published_at = published_at

            if existing.metrics is None:
                existing.metrics = MediaMetrics(
                    owner_user_id=owner_user_id,
                    views=views,
                    reach=reach,
                    likes=likes,
                    comments=comments,
                    shares=shares,
                    saves=saves,
                    total_interactions=total_interactions,
                    engagement_rate_by_reach=eng_dec,
                    save_rate=save_dec,
                    availability_notes=notes,
                    source_type=source_type,
                    source_id=source_id,
                    external_source_ref=external_source_ref,
                    collected_at=collected_at,
                    license_reference=license_reference,
                    data_freshness=data_freshness,
                )
            else:
                m = existing.metrics
                m.views = views
                m.reach = reach
                m.likes = likes
                m.comments = comments
                m.shares = shares
                m.saves = saves
                m.total_interactions = total_interactions
                m.engagement_rate_by_reach = eng_dec
                m.save_rate = save_dec
                m.availability_notes = notes
                m.source_id = source_id
                m.external_source_ref = external_source_ref
                m.collected_at = collected_at
                m.license_reference = license_reference
                m.data_freshness = data_freshness
            await self.db.flush()
            return existing

        media = CreatorMedia(
            owner_user_id=owner_user_id,
            creator_profile_id=creator_profile_id,
            import_job_id=import_job_id,
            external_media_id=external_media_id,
            external_source_ref=external_source_ref,
            shortcode=shortcode,
            dedup_key=dedup_key,
            media_type=media_type,
            media_product_type=media_product_type,
            caption=caption,
            hashtags=hashtags,
            permalink=permalink,
            video_duration_seconds=dur_dec,
            published_at=published_at,
            source_type=source_type,
            source_id=source_id,
            collected_at=collected_at,
            license_reference=license_reference,
            data_freshness=data_freshness,
        )
        media.metrics = MediaMetrics(
            owner_user_id=owner_user_id,
            views=views,
            reach=reach,
            likes=likes,
            comments=comments,
            shares=shares,
            saves=saves,
            total_interactions=total_interactions,
            engagement_rate_by_reach=eng_dec,
            save_rate=save_dec,
            availability_notes=notes,
            source_type=source_type,
            source_id=source_id,
            external_source_ref=external_source_ref,
            collected_at=collected_at,
            license_reference=license_reference,
            data_freshness=data_freshness,
        )
        self.db.add(media)
        await self.db.flush()
        return media
