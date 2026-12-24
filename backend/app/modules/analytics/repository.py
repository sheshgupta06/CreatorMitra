"""Owner-scoped repository for PerformanceHistory time-series queries."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.analytics.models import PerformanceHistory
from app.modules.analytics.schemas import PerformanceSummaryMetrics


class AnalyticsRepository:
    """Repository enforcing strict owner_user_id and source_type isolation."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_performance_paginated(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID,
        source_type: str,
        page: int = 1,
        page_size: int = 30,
        start_date: date | None = None,
        end_date: date | None = None,
        media_id: uuid.UUID | None = None,
    ) -> tuple[list[PerformanceHistory], int, PerformanceSummaryMetrics]:
        """Return paginated snapshots and non-fabricated summary for a single provenance source."""
        conditions = [
            PerformanceHistory.owner_user_id == owner_user_id,
            PerformanceHistory.creator_profile_id == creator_profile_id,
            PerformanceHistory.source_type == source_type,
        ]
        if start_date is not None:
            conditions.append(PerformanceHistory.snapshot_date >= start_date)
        if end_date is not None:
            conditions.append(PerformanceHistory.snapshot_date <= end_date)
        if media_id is not None:
            conditions.append(PerformanceHistory.media_id == media_id)

        is_public = source_type == "public_research"
        agg_row = (
            await self.db.execute(
                select(
                    func.count(PerformanceHistory.id),
                    func.sum(PerformanceHistory.views),
                    func.sum(PerformanceHistory.reach),
                    func.sum(PerformanceHistory.likes),
                    func.sum(PerformanceHistory.comments),
                    func.sum(PerformanceHistory.shares),
                    func.sum(PerformanceHistory.saves),
                    func.avg(PerformanceHistory.engagement_rate_by_reach),
                ).where(*conditions)
            )
        ).one()

        total = int(agg_row[0] or 0)
        summary = PerformanceSummaryMetrics(
            snapshots_count=total,
            total_views=int(agg_row[1]) if agg_row[1] is not None else None,
            total_reach=None if is_public or agg_row[2] is None else int(agg_row[2]),
            total_likes=int(agg_row[3]) if agg_row[3] is not None else None,
            total_comments=int(agg_row[4]) if agg_row[4] is not None else None,
            total_shares=int(agg_row[5]) if agg_row[5] is not None else None,
            total_saves=None if is_public or agg_row[6] is None else int(agg_row[6]),
            avg_engagement_rate_by_reach=(
                None
                if is_public or agg_row[7] is None
                else round(float(agg_row[7]), 4)
            ),
        )

        offset = (page - 1) * page_size
        rows = (
            await self.db.execute(
                select(PerformanceHistory)
                .where(*conditions)
                .order_by(
                    PerformanceHistory.snapshot_date.desc(),
                    PerformanceHistory.created_at.desc(),
                )
                .offset(offset)
                .limit(page_size)
            )
        ).scalars().all()
        return list(rows), total, summary

    async def record_media_snapshot(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID,
        media_id: uuid.UUID,
        snapshot_date: date,
        source_type: str,
        source_id: uuid.UUID,
        license_reference: str,
        data_freshness: str,
        collected_at: datetime,
        external_source_ref: str | None = None,
        views: int | None = None,
        reach: int | None = None,
        likes: int | None = None,
        comments: int | None = None,
        shares: int | None = None,
        saves: int | None = None,
        total_interactions: int | None = None,
        engagement_rate_by_reach: float | None = None,
    ) -> PerformanceHistory:
        """Upsert a daily PerformanceHistory row keyed by (media_id, snapshot_date, source_type)."""
        existing = (
            await self.db.execute(
                select(PerformanceHistory).where(
                    PerformanceHistory.media_id == media_id,
                    PerformanceHistory.snapshot_date == snapshot_date,
                    PerformanceHistory.source_type == source_type,
                )
            )
        ).scalar_one_or_none()
        eng_dec = (
            Decimal(str(round(engagement_rate_by_reach, 4)))
            if engagement_rate_by_reach is not None
            else None
        )
        if existing is not None:
            existing.views = views
            existing.reach = reach
            existing.likes = likes
            existing.comments = comments
            existing.shares = shares
            existing.saves = saves
            existing.total_interactions = total_interactions
            existing.engagement_rate_by_reach = eng_dec
            existing.source_id = source_id
            existing.external_source_ref = external_source_ref
            existing.collected_at = collected_at
            existing.license_reference = license_reference
            existing.data_freshness = data_freshness
            await self.db.flush()
            return existing

        snap = PerformanceHistory(
            owner_user_id=owner_user_id,
            creator_profile_id=creator_profile_id,
            media_id=media_id,
            snapshot_date=snapshot_date,
            views=views,
            reach=reach,
            likes=likes,
            comments=comments,
            shares=shares,
            saves=saves,
            total_interactions=total_interactions,
            engagement_rate_by_reach=eng_dec,
            source_type=source_type,
            source_id=source_id,
            external_source_ref=external_source_ref,
            collected_at=collected_at,
            license_reference=license_reference,
            data_freshness=data_freshness,
        )
        self.db.add(snap)
        await self.db.flush()
        return snap
