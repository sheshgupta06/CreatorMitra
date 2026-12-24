"""Owner-scoped service for Creator Discovery (real data only)."""

from __future__ import annotations

import uuid

from fastapi import status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.modules.creators.models import CreatorProfile
from app.modules.discovery.models import SavedDiscoveryCreator
from app.modules.discovery.schemas import (
    DiscoveryCreatorItem,
    DiscoverySearchResponse,
    SavedDiscoveryCreatorResponse,
    SavedDiscoveryListResponse,
    SaveDiscoveryCreatorRequest,
)


class CreatorDiscoveryService:
    """Searches only real owner-scoped CreatorProfile rows and saved discovery items."""

    async def search_creators(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        query: str | None = None,
        niche: str | None = None,
        min_followers: int | None = None,
        max_followers: int | None = None,
    ) -> DiscoverySearchResponse:
        saved_rows = list(
            (
                await db.execute(
                    select(SavedDiscoveryCreator).where(
                        SavedDiscoveryCreator.owner_user_id == owner_user_id
                    )
                )
            )
            .scalars()
            .all()
        )
        saved_usernames = {row.username.lower() for row in saved_rows}

        stmt = select(CreatorProfile).where(
            CreatorProfile.owner_user_id == owner_user_id
        )
        if query and query.strip():
            q = f"%{query.strip().lstrip('@')}%"
            stmt = stmt.where(
                or_(
                    CreatorProfile.username.ilike(q),
                    CreatorProfile.display_name.ilike(q),
                    CreatorProfile.detected_niche.ilike(q),
                    CreatorProfile.detected_category.ilike(q),
                )
            )
        if niche and niche.strip():
            n = f"%{niche.strip()}%"
            stmt = stmt.where(
                or_(
                    CreatorProfile.detected_niche.ilike(n),
                    CreatorProfile.detected_category.ilike(n),
                )
            )
        if min_followers is not None:
            stmt = stmt.where(CreatorProfile.followers_count >= min_followers)
        if max_followers is not None:
            stmt = stmt.where(CreatorProfile.followers_count <= max_followers)

        stmt = stmt.order_by(CreatorProfile.followers_count.desc().nulls_last())
        profiles = list((await db.execute(stmt)).scalars().all())

        items = [
            DiscoveryCreatorItem(
                creator_profile_id=p.id,
                username=p.username,
                full_name=p.display_name,
                profile_picture_url=p.profile_picture_url,
                followers_count=p.followers_count,
                following_count=p.following_count,
                media_count=p.media_count,
                niche=p.detected_niche,
                category=p.detected_category,
                source_type=p.source_type,
                is_saved=p.username.lower() in saved_usernames,
                profile_url=f"https://www.instagram.com/{p.username}/",
            )
            for p in profiles
        ]

        return DiscoverySearchResponse(items=items, total=len(items))

    async def list_saved(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
    ) -> SavedDiscoveryListResponse:
        stmt = (
            select(SavedDiscoveryCreator)
            .where(SavedDiscoveryCreator.owner_user_id == owner_user_id)
            .order_by(SavedDiscoveryCreator.created_at.desc())
        )
        rows = list((await db.execute(stmt)).scalars().all())
        return SavedDiscoveryListResponse(
            items=[
                SavedDiscoveryCreatorResponse(
                    id=row.id,
                    creator_profile_id=row.creator_profile_id,
                    username=row.username,
                    full_name=row.full_name,
                    profile_picture_url=row.profile_picture_url,
                    followers_count=row.followers_count,
                    following_count=row.following_count,
                    media_count=row.media_count,
                    niche=row.niche,
                    notes=row.notes,
                    source_type=row.source_type,
                    created_at=row.created_at,
                )
                for row in rows
            ]
        )

    async def save_creator(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: SaveDiscoveryCreatorRequest,
    ) -> SavedDiscoveryCreatorResponse:
        normalized_username = payload.username.strip().lstrip("@").lower()
        existing = (
            await db.execute(
                select(SavedDiscoveryCreator).where(
                    SavedDiscoveryCreator.owner_user_id == owner_user_id,
                    SavedDiscoveryCreator.username == normalized_username,
                )
            )
        ).scalar_one_or_none()

        if existing is not None:
            existing.full_name = payload.full_name or existing.full_name
            existing.profile_picture_url = (
                payload.profile_picture_url or existing.profile_picture_url
            )
            existing.followers_count = payload.followers_count
            existing.following_count = payload.following_count
            existing.media_count = payload.media_count
            existing.niche = payload.niche or existing.niche
            existing.notes = payload.notes if payload.notes is not None else existing.notes
            await db.flush()
            await db.refresh(existing)
            row = existing
        else:
            row = SavedDiscoveryCreator(
                owner_user_id=owner_user_id,
                creator_profile_id=payload.creator_profile_id,
                username=normalized_username,
                full_name=payload.full_name,
                profile_picture_url=payload.profile_picture_url,
                followers_count=payload.followers_count,
                following_count=payload.following_count,
                media_count=payload.media_count,
                niche=payload.niche,
                notes=payload.notes,
                source_type=payload.source_type,
            )
            db.add(row)
            await db.flush()
            await db.refresh(row)

        return SavedDiscoveryCreatorResponse(
            id=row.id,
            creator_profile_id=row.creator_profile_id,
            username=row.username,
            full_name=row.full_name,
            profile_picture_url=row.profile_picture_url,
            followers_count=row.followers_count,
            following_count=row.following_count,
            media_count=row.media_count,
            niche=row.niche,
            notes=row.notes,
            source_type=row.source_type,
            created_at=row.created_at,
        )

    async def delete_saved(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        saved_id: uuid.UUID,
    ) -> None:
        row = (
            await db.execute(
                select(SavedDiscoveryCreator).where(
                    SavedDiscoveryCreator.id == saved_id,
                    SavedDiscoveryCreator.owner_user_id == owner_user_id,
                )
            )
        ).scalar_one_or_none()
        if row is None:
            raise AppException(
                code="DISCOVERY_CREATOR_NOT_FOUND",
                message="Saved creator not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        await db.delete(row)
        await db.flush()
