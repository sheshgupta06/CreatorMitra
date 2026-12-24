"""Owner-scoped repository for AudienceInsights demographic breakdowns."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audience.models import AudienceInsights


class AudienceRepository:
    """Repository enforcing strict owner_user_id and non-public-research constraints."""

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
        breakdown_type: str | None = None,
        metric_name: str | None = None,
        period: str | None = None,
    ) -> tuple[list[AudienceInsights], int]:
        """Return paginated AudienceInsights scoped strictly by owner and provenance."""
        conditions = [
            AudienceInsights.owner_user_id == owner_user_id,
            AudienceInsights.creator_profile_id == creator_profile_id,
            AudienceInsights.source_type == source_type,
        ]
        if breakdown_type is not None:
            conditions.append(AudienceInsights.breakdown_type == breakdown_type)
        if metric_name is not None:
            conditions.append(AudienceInsights.metric_name == metric_name)
        if period is not None:
            conditions.append(AudienceInsights.period == period)

        total = int(
            (
                await self.db.execute(select(func.count(AudienceInsights.id)).where(*conditions))
            ).scalar_one()
        )
        offset = (page - 1) * page_size
        rows = (
            await self.db.execute(
                select(AudienceInsights)
                .where(*conditions)
                .order_by(
                    AudienceInsights.breakdown_type.asc(),
                    AudienceInsights.metric_name.asc(),
                    AudienceInsights.updated_at.desc(),
                )
                .offset(offset)
                .limit(page_size)
            )
        ).scalars().all()
        return list(rows), total
