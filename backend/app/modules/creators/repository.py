"""Owner-scoped repository for CreatorProfile, ContentCategory, and CreatorCategory."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import case, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.core import DataSource, SocialAccount
from app.modules.creators.models import ContentCategory, CreatorCategory, CreatorProfile


class CreatorRepository:
    """Repository enforcing strict owner_user_id tenant isolation on every creator query."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id_for_owner(
        self,
        *,
        creator_id: uuid.UUID,
        owner_user_id: uuid.UUID,
        include_categories: bool = False,
    ) -> CreatorProfile | None:
        """Fetch a single creator profile strictly scoped to `owner_user_id`."""
        stmt = select(CreatorProfile).where(
            CreatorProfile.id == creator_id,
            CreatorProfile.owner_user_id == owner_user_id,
        )
        if include_categories:
            stmt = stmt.options(
                selectinload(CreatorProfile.category_links).selectinload(CreatorCategory.category)
            )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_primary_for_owner(
        self,
        *,
        owner_user_id: uuid.UUID,
        source_type: str | None = None,
    ) -> CreatorProfile | None:
        """Fetch the authenticated user's primary profile without mixing synthetic/public data."""
        stmt = (
            select(CreatorProfile)
            .where(CreatorProfile.owner_user_id == owner_user_id)
            .options(
                selectinload(CreatorProfile.category_links).selectinload(CreatorCategory.category)
            )
        )
        if source_type is not None:
            stmt = stmt.where(CreatorProfile.source_type == source_type)
        else:
            stmt = stmt.where(
                CreatorProfile.source_type.in_(("instagram_api", "user_upload"))
            ).order_by(
                case((CreatorProfile.source_type == "instagram_api", 0), else_=1),
                CreatorProfile.updated_at.desc(),
            )
        result = await self.db.execute(stmt.limit(1))
        return result.scalar_one_or_none()

    async def list_for_owner_paginated(
        self,
        *,
        owner_user_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        source_type: str | None = None,
        include_synthetic: bool = False,
        include_public_research: bool = False,
    ) -> tuple[list[CreatorProfile], int]:
        """List creator profiles for `owner_user_id` keeping non-private sources opt-in."""
        conditions = [CreatorProfile.owner_user_id == owner_user_id]
        if source_type is not None:
            conditions.append(CreatorProfile.source_type == source_type)
        else:
            excluded: list[str] = []
            if not include_synthetic:
                excluded.append("synthetic_demo")
            if not include_public_research:
                excluded.append("public_research")
            if excluded:
                conditions.append(CreatorProfile.source_type.notin_(excluded))

        total = int(
            (
                await self.db.execute(
                    select(func.count(CreatorProfile.id)).where(*conditions)
                )
            ).scalar_one()
        )
        offset = (page - 1) * page_size
        rows = (
            await self.db.execute(
                select(CreatorProfile)
                .where(*conditions)
                .order_by(CreatorProfile.updated_at.desc(), CreatorProfile.created_at.desc())
                .offset(offset)
                .limit(page_size)
            )
        ).scalars().all()
        return list(rows), total

    async def upsert_profile(
        self,
        *,
        owner_user_id: uuid.UUID,
        username: str,
        source_type: str,
        source_id: uuid.UUID,
        license_reference: str,
        data_freshness: str,
        collected_at: datetime,
        import_job_id: uuid.UUID | None = None,
        social_account_id: uuid.UUID | None = None,
        external_source_ref: str | None = None,
        display_name: str | None = None,
        bio: str | None = None,
        profile_picture_url: str | None = None,
        account_type: str | None = None,
        followers_count: int | None = None,
        following_count: int | None = None,
        media_count: int | None = None,
    ) -> CreatorProfile:
        """Create or update a normalized CreatorProfile scoped by (owner, source_type, username)."""
        normalized_username = username.strip()
        existing = (
            await self.db.execute(
                select(CreatorProfile).where(
                    CreatorProfile.owner_user_id == owner_user_id,
                    CreatorProfile.source_type == source_type,
                    CreatorProfile.username == normalized_username,
                )
            )
        ).scalar_one_or_none()

        if existing is not None:
            existing.source_id = source_id
            existing.license_reference = license_reference
            existing.data_freshness = data_freshness
            existing.collected_at = collected_at
            if import_job_id is not None:
                existing.import_job_id = import_job_id
            if social_account_id is not None:
                existing.social_account_id = social_account_id
            if external_source_ref is not None:
                existing.external_source_ref = external_source_ref
            if display_name is not None:
                existing.display_name = display_name
            if bio is not None:
                existing.bio = bio
            if profile_picture_url is not None:
                existing.profile_picture_url = profile_picture_url
            if account_type is not None:
                existing.account_type = account_type
            if followers_count is not None:
                existing.followers_count = followers_count
            if following_count is not None:
                existing.following_count = following_count
            if media_count is not None:
                existing.media_count = media_count
            await self.db.flush()
            return existing

        profile = CreatorProfile(
            owner_user_id=owner_user_id,
            social_account_id=social_account_id,
            import_job_id=import_job_id,
            username=normalized_username,
            display_name=display_name,
            bio=bio,
            profile_picture_url=profile_picture_url,
            account_type=account_type,
            followers_count=followers_count,
            following_count=following_count,
            media_count=media_count,
            source_type=source_type,
            source_id=source_id,
            external_source_ref=external_source_ref,
            collected_at=collected_at,
            license_reference=license_reference,
            data_freshness=data_freshness,
        )
        self.db.add(profile)
        await self.db.flush()
        return profile

    async def list_active_categories(self) -> list[ContentCategory]:
        """Return all active ContentCategory taxonomy rows visible under RLS."""
        rows = (
            await self.db.execute(
                select(ContentCategory)
                .where(ContentCategory.is_active.is_(True))
                .order_by(ContentCategory.name.asc())
            )
        ).scalars().all()
        return list(rows)

    async def get_active_categories_by_ids(
        self, category_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, ContentCategory]:
        """Resolve active ContentCategory records matching requested UUIDs."""
        if not category_ids:
            return {}
        rows = (
            await self.db.execute(
                select(ContentCategory).where(
                    ContentCategory.id.in_(category_ids),
                    ContentCategory.is_active.is_(True),
                )
            )
        ).scalars().all()
        return {row.id: row for row in rows}

    async def get_data_source_by_id(self, source_id: uuid.UUID) -> DataSource | None:
        """Fetch verified DataSource metadata visible under runtime RLS."""
        result = await self.db.execute(select(DataSource).where(DataSource.id == source_id))
        return result.scalar_one_or_none()

    async def get_or_create_hikerapi_data_source(self) -> DataSource:
        """Resolve or create the verified HikerAPI public-data source without a migration."""
        result = await self.db.execute(
            select(DataSource)
            .where(
                DataSource.name == "HikerAPI Public Instagram",
                DataSource.source_type == "paid_provider",
                DataSource.audit_status == "verified",
            )
            .limit(1)
        )
        source = result.scalar_one_or_none()
        if source is not None:
            return source

        source = DataSource(
            name="HikerAPI Public Instagram",
            source_type="paid_provider",
            origin_url="https://api.hikerapi.com",
            license_reference="hikerapi_public_profile",
            audit_status="verified",
            notes="Public profile data only; not official Instagram Insights.",
        )
        self.db.add(source)
        await self.db.flush()
        return source

    async def get_or_create_hikerapi_connection(
        self,
        *,
        owner_user_id: uuid.UUID,
        provider_id: str,
        username: str,
        synced_at: datetime,
    ) -> SocialAccount:
        """Create or refresh a per-user public-profile connection without OAuth tokens."""
        internal_ig_user_id = f"public:{owner_user_id}:{provider_id}"
        result = await self.db.execute(
            select(SocialAccount).where(
                SocialAccount.owner_user_id == owner_user_id,
                SocialAccount.platform == "instagram",
                SocialAccount.ig_user_id == internal_ig_user_id,
            )
        )
        connection = result.scalar_one_or_none()
        if connection is None:
            connection = SocialAccount(
                owner_user_id=owner_user_id,
                platform="instagram",
                ig_user_id=internal_ig_user_id,
                username=username,
                account_type=None,
                connection_status="connected",
                granted_scopes=["PUBLIC_PROFILE"],
                last_synced_at=synced_at,
            )
            self.db.add(connection)
        else:
            connection.username = username
            connection.connection_status = "connected"
            connection.last_synced_at = synced_at
            connection.granted_scopes = ["PUBLIC_PROFILE"]
        await self.db.flush()
        return connection

    async def list_hikerapi_connections(
        self,
        *,
        owner_user_id: uuid.UUID,
    ) -> list[tuple[CreatorProfile, SocialAccount]]:
        """List only owner-scoped public-profile connections with live connection rows."""
        result = await self.db.execute(
            select(CreatorProfile, SocialAccount)
            .join(
                SocialAccount,
                CreatorProfile.social_account_id == SocialAccount.id,
            )
            .where(
                CreatorProfile.owner_user_id == owner_user_id,
                SocialAccount.owner_user_id == owner_user_id,
                CreatorProfile.source_type == "public_research",
                CreatorProfile.external_source_ref == "HIKERAPI_PUBLIC",
                SocialAccount.granted_scopes.contains(["PUBLIC_PROFILE"]),
            )
            .order_by(CreatorProfile.updated_at.desc())
        )
        return [(profile, connection) for profile, connection in result.all()]

    async def disconnect_hikerapi_connection(
        self,
        *,
        owner_user_id: uuid.UUID,
        profile_id: uuid.UUID,
    ) -> bool:
        """Remove only the explicit public-profile connection; retain historical profile data."""
        result = await self.db.execute(
            select(CreatorProfile, SocialAccount)
            .join(
                SocialAccount,
                CreatorProfile.social_account_id == SocialAccount.id,
            )
            .where(
                CreatorProfile.id == profile_id,
                CreatorProfile.owner_user_id == owner_user_id,
                SocialAccount.owner_user_id == owner_user_id,
                CreatorProfile.source_type == "public_research",
                CreatorProfile.external_source_ref == "HIKERAPI_PUBLIC",
                SocialAccount.granted_scopes.contains(["PUBLIC_PROFILE"]),
            )
        )
        row = result.one_or_none()
        if row is None:
            return False
        _profile, connection = row
        await self.db.delete(connection)
        await self.db.flush()
        return True

    async def replace_profile_categories(
        self,
        *,
        profile: CreatorProfile,
        assignments: list[tuple[uuid.UUID, bool, float | None]],
    ) -> None:
        """Replace CreatorCategory assignments for `profile` preserving provenance."""
        await self.db.execute(
            delete(CreatorCategory).where(
                CreatorCategory.creator_profile_id == profile.id,
                CreatorCategory.owner_user_id == profile.owner_user_id,
            )
        )
        now = datetime.now(UTC)
        for category_id, is_primary, confidence in assignments:
            self.db.add(
                CreatorCategory(
                    owner_user_id=profile.owner_user_id,
                    creator_profile_id=profile.id,
                    category_id=category_id,
                    is_primary=is_primary,
                    confidence_score=(
                        Decimal(str(round(confidence, 4))) if confidence is not None else None
                    ),
                    source_type=profile.source_type,
                    source_id=profile.source_id,
                    external_source_ref=profile.external_source_ref,
                    collected_at=now,
                    license_reference=profile.license_reference,
                    data_freshness=profile.data_freshness,
                )
            )
        await self.db.flush()
