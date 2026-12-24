"""Owner-scoped read repository feeding the Creator Intelligence Engine."""

import uuid
from datetime import UTC, date, datetime, time

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.analytics.models import PerformanceHistory
from app.modules.creators.models import CreatorProfile
from app.modules.creators.repository import CreatorRepository
from app.modules.media.models import CreatorMedia


class IntelligenceRepository:
    """Loads tenant-isolated creator profiles, media, metrics, and performance snapshots."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self._creator_repo = CreatorRepository(db)

    async def resolve_profile_for_owner(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_id: uuid.UUID | None = None,
        source_type: str | None = None,
    ) -> CreatorProfile | None:
        """Resolve an owned CreatorProfile without silently mixing synthetic/public sources."""
        if creator_id is not None:
            return await self._creator_repo.get_by_id_for_owner(
                creator_id=creator_id,
                owner_user_id=owner_user_id,
                include_categories=True,
            )
        return await self._creator_repo.get_primary_for_owner(
            owner_user_id=owner_user_id,
            source_type=source_type,
        )

    async def load_media_for_profile(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID,
        source_type: str,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[CreatorMedia]:
        """Load CreatorMedia + MediaMetrics strictly scoped to owner, profile, and source."""
        conditions = [
            CreatorMedia.owner_user_id == owner_user_id,
            CreatorMedia.creator_profile_id == creator_profile_id,
            CreatorMedia.source_type == source_type,
        ]
        if start_date is not None:
            conditions.append(
                CreatorMedia.published_at >= datetime.combine(start_date, time.min, tzinfo=UTC)
            )
        if end_date is not None:
            conditions.append(
                CreatorMedia.published_at <= datetime.combine(end_date, time.max, tzinfo=UTC)
            )
        rows = (
            await self.db.execute(
                select(CreatorMedia)
                .where(*conditions)
                .options(selectinload(CreatorMedia.metrics))
                .order_by(CreatorMedia.published_at.asc(), CreatorMedia.created_at.asc())
            )
        ).scalars().all()
        return list(rows)

    async def load_performance_history(
        self,
        *,
        owner_user_id: uuid.UUID,
        creator_profile_id: uuid.UUID,
        source_type: str,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[PerformanceHistory]:
        """Load chronological PerformanceHistory rows scoped by owner, profile, and source."""
        conditions = [
            PerformanceHistory.owner_user_id == owner_user_id,
            PerformanceHistory.creator_profile_id == creator_profile_id,
            PerformanceHistory.source_type == source_type,
        ]
        if start_date is not None:
            conditions.append(PerformanceHistory.snapshot_date >= start_date)
        if end_date is not None:
            conditions.append(PerformanceHistory.snapshot_date <= end_date)
        rows = (
            await self.db.execute(
                select(PerformanceHistory)
                .where(*conditions)
                .order_by(
                    PerformanceHistory.snapshot_date.asc(),
                    PerformanceHistory.created_at.asc(),
                )
            )
        ).scalars().all()
        return list(rows)
