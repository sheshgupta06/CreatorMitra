"""Service boundary for optional HikerAPI public profile operations."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.models.core import SocialAccount
from app.modules.creators.repository import CreatorRepository
from app.modules.hikerapi.provider import HikerAPIProvider
from app.modules.hikerapi.schemas import (
    HikerAPIConnectionResponse,
    HikerAPIPublicProfile,
    HikerAPIStatusResponse,
    HikerAPISyncContentResponse,
)
from app.modules.media.models import CreatorMedia, MediaMetrics
from app.schemas.common import ProvenanceMetadata, build_provenance_metadata

_HASHTAG_RE = re.compile(r"#([A-Za-z0-9_]+)")

HIKERAPI_PUBLIC_SOURCE_REF = "HIKERAPI_PUBLIC"


class HikerAPIService:
    """Orchestrate explicit, authenticated HikerAPI requests."""

    def __init__(self, provider: HikerAPIProvider) -> None:
        self._provider = provider

    async def get_status(self) -> HikerAPIStatusResponse:
        """Check configuration and, when configured, live account balance."""
        if not self._provider.is_configured:
            return HikerAPIStatusResponse(
                configured=False,
                available=False,
                balance=None,
            )
        balance = await self._provider.get_balance()
        return HikerAPIStatusResponse(
            configured=True,
            available=True,
            balance=balance,
        )

    async def lookup_public_profile(self, username: str) -> HikerAPIPublicProfile:
        """Look up a validated public Instagram username."""
        return await self._provider.get_public_profile(username)


class HikerAPIProfileStore:
    """Persist HikerAPI public-profile snapshots with explicit public-research provenance."""

    def __init__(self, repository: CreatorRepository) -> None:
        self._repository = repository

    async def store(
        self,
        *,
        owner_user_id: uuid.UUID,
        profile: HikerAPIPublicProfile,
    ) -> tuple[uuid.UUID, ProvenanceMetadata]:
        source = await self._repository.get_or_create_hikerapi_data_source()
        collected_at = datetime.now(UTC)
        connection = await self._repository.get_or_create_hikerapi_connection(
            owner_user_id=owner_user_id,
            provider_id=profile.pk,
            username=profile.username or "",
            synced_at=collected_at,
        )
        stored = await self._repository.upsert_profile(
            owner_user_id=owner_user_id,
            username=profile.username or "",
            source_type="public_research",
            source_id=source.id,
            license_reference=source.license_reference,
            data_freshness="hikerapi_public_snapshot",
            collected_at=collected_at,
            social_account_id=connection.id,
            external_source_ref=HIKERAPI_PUBLIC_SOURCE_REF,
            display_name=profile.full_name,
            bio=profile.biography,
            profile_picture_url=profile.profile_pic_url_hd or profile.profile_pic_url,
            followers_count=profile.follower_count,
            following_count=profile.following_count,
            media_count=profile.media_count,
        )
        provenance = build_provenance_metadata(
            source_type="public_research",
            source_id=source.id,
            external_source_ref=HIKERAPI_PUBLIC_SOURCE_REF,
            collected_at=collected_at,
            license_reference=source.license_reference,
            data_freshness="hikerapi_public_snapshot",
        )
        return stored.id, provenance

    async def list_connections(
        self,
        *,
        owner_user_id: uuid.UUID,
    ) -> list[HikerAPIConnectionResponse]:
        """Return PostgreSQL-authoritative owner-scoped public-profile connections."""
        rows = await self._repository.list_hikerapi_connections(owner_user_id=owner_user_id)
        connections: list[HikerAPIConnectionResponse] = []
        for profile, connection in rows:
            provenance = build_provenance_metadata(
                source_type="public_research",
                source_id=profile.source_id,
                external_source_ref=HIKERAPI_PUBLIC_SOURCE_REF,
                collected_at=profile.collected_at,
                license_reference=profile.license_reference,
                data_freshness=profile.data_freshness,
            )
            connections.append(
                HikerAPIConnectionResponse(
                    profile_id=profile.id,
                    social_account_id=connection.id,
                    username=profile.username,
                    full_name=profile.display_name,
                    profile_picture_url=profile.profile_picture_url,
                    follower_count=profile.followers_count,
                    following_count=profile.following_count,
                    media_count=profile.media_count,
                    connection_status="connected",
                    sync_status="synced" if connection.last_synced_at else "pending",
                    last_synced_at=connection.last_synced_at,
                    provenance=provenance,
                )
            )
        return connections

    async def disconnect(
        self,
        *,
        owner_user_id: uuid.UUID,
        profile_id: uuid.UUID,
    ) -> bool:
        """Explicitly remove only the connection row, preserving historical profile data."""
        return await self._repository.disconnect_hikerapi_connection(
            owner_user_id=owner_user_id,
            profile_id=profile_id,
        )

    async def sync_content(
        self,
        db: AsyncSession,
        *,
        owner_user_id: uuid.UUID,
        profile_id: uuid.UUID,
        service: HikerAPIService,
    ) -> HikerAPISyncContentResponse:
        """Fetch and persist public posts/Reels for an owned saved profile."""
        profile = await self._repository.get_by_id_for_owner(
            creator_id=profile_id,
            owner_user_id=owner_user_id,
        )
        if profile is None:
            raise AppException(
                code="PUBLIC_PROFILE_NOT_FOUND",
                message="Saved Instagram profile not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        provider_user_id: str | None = None
        social_account: SocialAccount | None = None
        if profile.social_account_id is not None:
            social_account = (
                await db.execute(
                    select(SocialAccount).where(
                        SocialAccount.id == profile.social_account_id,
                        SocialAccount.owner_user_id == owner_user_id,
                    )
                )
            ).scalar_one_or_none()
            if social_account is not None:
                provider_user_id = social_account.ig_user_id

        if not provider_user_id:
            fetched_profile = await service.lookup_public_profile(profile.username)
            provider_user_id = fetched_profile.pk

        raw_items = await service._provider.get_user_medias(provider_user_id)
        source = await self._repository.get_or_create_hikerapi_data_source()
        collected_at = datetime.now(UTC)

        synced_count = 0
        for raw in raw_items[:12]:
            external_id = str(raw.get("pk") or raw.get("id") or "").strip()
            shortcode = str(raw.get("code") or "").strip() or None
            if not external_id and not shortcode:
                continue
            dedup_key = f"hikerapi:{external_id or shortcode}"

            raw_media_type = raw.get("media_type")
            if raw_media_type in (2, "VIDEO"):
                media_type = "VIDEO"
            elif raw_media_type in (8, "CAROUSEL_ALBUM"):
                media_type = "CAROUSEL_ALBUM"
            else:
                media_type = "IMAGE"

            product_type_raw = str(raw.get("product_type") or "").lower()
            media_product_type = (
                "REELS"
                if product_type_raw == "clips" or media_type == "VIDEO"
                else "FEED"
            )

            caption = _extract_caption(raw)
            hashtags = list(dict.fromkeys(_HASHTAG_RE.findall(caption))) if caption else []
            taken_at_raw = raw.get("taken_at")
            published_at = _parse_taken_at(taken_at_raw, fallback=collected_at)

            duration_raw = raw.get("video_duration")
            duration_seconds = (
                int(round(float(duration_raw)))
                if isinstance(duration_raw, (int, float)) and duration_raw >= 0
                else None
            )

            permalink = (
                f"https://www.instagram.com/reel/{shortcode}/"
                if shortcode and media_product_type == "REELS"
                else f"https://www.instagram.com/p/{shortcode}/"
                if shortcode
                else None
            )

            existing = (
                await db.execute(
                    select(CreatorMedia).where(
                        CreatorMedia.creator_profile_id == profile.id,
                        CreatorMedia.source_type == "public_research",
                        CreatorMedia.dedup_key == dedup_key,
                    )
                )
            ).scalar_one_or_none()

            if existing is None:
                media_row = CreatorMedia(
                    owner_user_id=owner_user_id,
                    creator_profile_id=profile.id,
                    external_media_id=external_id or None,
                    shortcode=shortcode,
                    dedup_key=dedup_key,
                    media_type=media_type,
                    media_product_type=media_product_type,
                    caption=caption or None,
                    hashtags=hashtags,
                    permalink=permalink,
                    video_duration_seconds=duration_seconds,
                    published_at=published_at,
                    source_type="public_research",
                    source_id=source.id,
                    external_source_ref=HIKERAPI_PUBLIC_SOURCE_REF,
                    collected_at=collected_at,
                    license_reference=source.license_reference,
                    data_freshness="hikerapi_public_snapshot",
                )
                db.add(media_row)
                await db.flush()
            else:
                media_row = existing
                media_row.caption = caption or media_row.caption
                media_row.hashtags = hashtags or media_row.hashtags
                media_row.permalink = permalink or media_row.permalink
                media_row.collected_at = collected_at

            likes = _non_negative_int(raw.get("like_count"))
            comments = _non_negative_int(raw.get("comment_count"))
            views = _non_negative_int(raw.get("play_count")) or _non_negative_int(
                raw.get("view_count")
            )

            existing_metrics = (
                await db.execute(
                    select(MediaMetrics).where(MediaMetrics.media_id == media_row.id)
                )
            ).scalar_one_or_none()
            if existing_metrics is None:
                db.add(
                    MediaMetrics(
                        owner_user_id=owner_user_id,
                        media_id=media_row.id,
                        views=views,
                        reach=None,
                        likes=likes,
                        comments=comments,
                        shares=None,
                        saves=None,
                        total_interactions=None,
                        engagement_rate_by_reach=None,
                        save_rate=None,
                        availability_notes={
                            "reach": "Unavailable in public HikerAPI data",
                            "shares": "Unavailable in public HikerAPI data",
                            "saves": "Unavailable in public HikerAPI data",
                        },
                        source_type="public_research",
                        source_id=source.id,
                        external_source_ref=HIKERAPI_PUBLIC_SOURCE_REF,
                        collected_at=collected_at,
                        license_reference=source.license_reference,
                        data_freshness="hikerapi_public_snapshot",
                    )
                )
            else:
                if views is not None:
                    existing_metrics.views = views
                if likes is not None:
                    existing_metrics.likes = likes
                if comments is not None:
                    existing_metrics.comments = comments
                existing_metrics.collected_at = collected_at

            synced_count += 1

        if social_account is not None:
            social_account.last_synced_at = collected_at

        provenance = build_provenance_metadata(
            source_type="public_research",
            source_id=source.id,
            external_source_ref=HIKERAPI_PUBLIC_SOURCE_REF,
            collected_at=collected_at,
            license_reference=source.license_reference,
            data_freshness="hikerapi_public_snapshot",
        )
        return HikerAPISyncContentResponse(
            profile_id=profile.id,
            username=profile.username,
            synced_count=synced_count,
            last_synced_at=collected_at,
            provenance=provenance,
        )


def _extract_caption(raw: dict[str, Any]) -> str:
    caption_val = raw.get("caption_text")
    if isinstance(caption_val, str):
        return caption_val.strip()
    cap_obj = raw.get("caption")
    if isinstance(cap_obj, str):
        return cap_obj.strip()
    if isinstance(cap_obj, dict) and isinstance(cap_obj.get("text"), str):
        return str(cap_obj["text"]).strip()
    return ""


def _parse_taken_at(value: Any, *, fallback: datetime) -> datetime:
    if isinstance(value, (int, float)) and value > 0:
        return datetime.fromtimestamp(float(value), tz=UTC)
    if isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
        except ValueError:
            return fallback
    return fallback


def _non_negative_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and value >= 0:
        return int(value)
    return None
