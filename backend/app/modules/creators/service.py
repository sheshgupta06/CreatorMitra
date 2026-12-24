"""Service layer for CreatorProfile retrieval, self-updates, and ContentCategory discovery."""

import uuid
from typing import cast

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.modules.creators.models import ContentCategory, CreatorCategory, CreatorProfile
from app.modules.creators.repository import CreatorRepository
from app.modules.creators.schemas import (
    AccountType,
    ContentCategoryListResponse,
    ContentCategoryResponse,
    CreatorCategoryResponse,
    CreatorProfileDetailResponse,
    CreatorProfileListResponse,
    CreatorProfileSummary,
    CreatorProfileUpdateRequest,
)
from app.schemas.common import (
    ProvenanceSource,
    build_pagination_meta,
    build_provenance_metadata,
)


def _to_provenance(profile: CreatorProfile | CreatorCategory):  # type: ignore[no-untyped-def]
    return build_provenance_metadata(
        source_type=profile.source_type,
        source_id=profile.source_id,
        external_source_ref=profile.external_source_ref,
        collected_at=profile.collected_at,
        license_reference=profile.license_reference,
        data_freshness=profile.data_freshness,
    )


def _to_category_response(link: CreatorCategory) -> CreatorCategoryResponse:
    return CreatorCategoryResponse(
        id=link.id,
        category_id=link.category_id,
        slug=link.category.slug,
        name=link.category.name,
        is_primary=link.is_primary,
        confidence_score=(
            float(link.confidence_score) if link.confidence_score is not None else None
        ),
        provenance=_to_provenance(link),
    )


def _to_profile_summary(profile: CreatorProfile) -> CreatorProfileSummary:
    return CreatorProfileSummary(
        id=profile.id,
        social_account_id=profile.social_account_id,
        import_job_id=profile.import_job_id,
        username=profile.username,
        display_name=profile.display_name,
        bio=profile.bio,
        profile_picture_url=profile.profile_picture_url,
        account_type=cast(AccountType | None, profile.account_type),
        followers_count=profile.followers_count,
        following_count=profile.following_count,
        media_count=profile.media_count,
        detected_niche=profile.detected_niche,
        detected_category=profile.detected_category,
        provenance=_to_provenance(profile),
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def _to_profile_detail(profile: CreatorProfile) -> CreatorProfileDetailResponse:
    summary = _to_profile_summary(profile)
    categories = [_to_category_response(link) for link in profile.category_links]
    return CreatorProfileDetailResponse(
        **summary.model_dump(),
        categories=categories,
    )


def _to_taxonomy_item(category: ContentCategory) -> ContentCategoryResponse:
    return ContentCategoryResponse(
        id=category.id,
        slug=category.slug,
        name=category.name,
        parent_category_id=category.parent_category_id,
        description=category.description,
        is_active=category.is_active,
    )


class CreatorService:
    """Coordinates owner-isolated creator profile operations and category assignment."""

    async def get_my_profile(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        source_type: ProvenanceSource | None = None,
    ) -> CreatorProfileDetailResponse:
        """Return authenticated user's primary profile or fail closed with 404."""
        repo = CreatorRepository(db)
        profile = await repo.get_primary_for_owner(
            owner_user_id=owner_user_id,
            source_type=source_type,
        )
        if profile is None:
            raise AppException(
                code="CREATOR_PROFILE_NOT_FOUND",
                message="No creator profile found for this account.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return _to_profile_detail(profile)

    async def list_my_profiles(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        source_type: ProvenanceSource | None = None,
        include_synthetic: bool = False,
        include_public_research: bool = False,
    ) -> CreatorProfileListResponse:
        """Return paginated owner-scoped creator profiles respecting provenance isolation."""
        repo = CreatorRepository(db)
        profiles, total = await repo.list_for_owner_paginated(
            owner_user_id=owner_user_id,
            page=page,
            page_size=page_size,
            source_type=source_type,
            include_synthetic=include_synthetic,
            include_public_research=include_public_research,
        )
        return CreatorProfileListResponse(
            items=[_to_profile_summary(item) for item in profiles],
            pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total),
        )

    async def get_profile_by_id(
        self,
        db: AsyncSession,
        *,
        creator_id: uuid.UUID,
        owner_user_id: uuid.UUID,
    ) -> CreatorProfileDetailResponse:
        """Retrieve a specific creator profile only if owned by `owner_user_id`."""
        repo = CreatorRepository(db)
        profile = await repo.get_by_id_for_owner(
            creator_id=creator_id,
            owner_user_id=owner_user_id,
            include_categories=True,
        )
        if profile is None:
            raise AppException(
                code="CREATOR_PROFILE_NOT_FOUND",
                message="Creator profile was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return _to_profile_detail(profile)

    async def update_my_profile(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        payload: CreatorProfileUpdateRequest,
    ) -> CreatorProfileDetailResponse:
        """Update editable profile metadata & category mappings strictly for owner."""
        repo = CreatorRepository(db)
        if payload.creator_id is not None:
            profile = await repo.get_by_id_for_owner(
                creator_id=payload.creator_id,
                owner_user_id=owner_user_id,
                include_categories=True,
            )
        else:
            profile = await repo.get_primary_for_owner(
                owner_user_id=owner_user_id,
                source_type=payload.source_type,
            )

        if profile is None:
            raise AppException(
                code="CREATOR_PROFILE_NOT_FOUND",
                message="Creator profile was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        fields_set = payload.model_fields_set
        if "display_name" in fields_set:
            profile.display_name = payload.display_name
        if "bio" in fields_set:
            profile.bio = payload.bio
        if "account_type" in fields_set:
            profile.account_type = payload.account_type
        if "detected_niche" in fields_set:
            profile.detected_niche = payload.detected_niche
        if "detected_category" in fields_set:
            profile.detected_category = payload.detected_category

        if payload.category_assignments is not None:
            requested_ids = [item.category_id for item in payload.category_assignments]
            valid_categories = await repo.get_active_categories_by_ids(requested_ids)
            missing_ids = [str(cid) for cid in requested_ids if cid not in valid_categories]
            if missing_ids:
                raise AppException(
                    code="CONTENT_CATEGORY_NOT_FOUND",
                    message="One or more requested content categories do not exist.",
                    status_code=status.HTTP_404_NOT_FOUND,
                    details={"missing_category_ids": missing_ids},
                )
            await repo.replace_profile_categories(
                profile=profile,
                assignments=[
                    (item.category_id, item.is_primary, item.confidence_score)
                    for item in payload.category_assignments
                ],
            )
            await db.refresh(profile, attribute_names=["category_links"])

        await db.flush()
        reloaded = await repo.get_by_id_for_owner(
            creator_id=profile.id,
            owner_user_id=owner_user_id,
            include_categories=True,
        )
        assert reloaded is not None
        return _to_profile_detail(reloaded)

    async def list_categories(self, db: AsyncSession) -> ContentCategoryListResponse:
        """List active canonical content categories."""
        repo = CreatorRepository(db)
        categories = await repo.list_active_categories()
        return ContentCategoryListResponse(
            items=[_to_taxonomy_item(cat) for cat in categories]
        )
