"""Tenant-scoped persistence for Instagram Unified Login connections."""

from __future__ import annotations

import hashlib
import re
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.base import utc_now
from app.models.core import (
    DataSource,
    InstagramBusinessConnection,
    OAuthToken,
    SocialAccount,
)
from app.modules.auth.token_vault import TokenVaultError, TokenVaultService
from app.modules.creators.repository import CreatorRepository
from app.modules.instagram.provider import (
    InstagramAccount,
    InstagramUnifiedLoginClient,
    MetaAccessToken,
)
from app.modules.instagram.schemas import (
    InstagramConfigStatusResponse,
    InstagramGraphSyncResponse,
    InstagramTokenValidationResponse,
)
from app.modules.media.models import CreatorMedia, MediaMetrics

logger = get_logger(__name__)
_HASHTAG_RE = re.compile(r"#([A-Za-z0-9_]+)")


def get_instagram_config_status(settings: Settings) -> InstagramConfigStatusResponse:
    """Return non-secret boolean status of Meta Unified Login & TokenVault config."""
    app_id_ok = bool((settings.meta_app_id or "").strip())
    app_secret_ok = bool((settings.meta_app_secret or "").strip())
    config_id_ok = bool((settings.meta_login_config_id or "").strip())
    redirect_uri_ok = bool((settings.meta_redirect_uri or "").strip())
    vault_ok = bool(settings.token_encryption_key_ring)
    return InstagramConfigStatusResponse(
        app_id_configured=app_id_ok,
        app_secret_configured=app_secret_ok,
        config_id_configured=config_id_ok,
        redirect_uri_configured=redirect_uri_ok,
        token_vault_configured=vault_ok,
        oauth_ready=(
            app_id_ok
            and app_secret_ok
            and config_id_ok
            and redirect_uri_ok
            and vault_ok
        ),
        api_version=settings.instagram_api_version,
    )


def effective_account_connection_status(
    account_status: str,
    connection_status: str | None,
    expires_at: datetime | None,
    *,
    now: datetime | None = None,
) -> str:
    """Report expired finite Unified Login tokens without treating non-expiring tokens as stale."""
    if account_status != "connected":
        return account_status
    if connection_status is not None and connection_status != "connected":
        return connection_status
    if expires_at is None:
        return "connected"

    current_time = now or datetime.now(UTC)
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=UTC)
    expiration = expires_at
    if expiration.tzinfo is None:
        expiration = expiration.replace(tzinfo=UTC)
    return "expired" if expiration <= current_time else "connected"


async def persist_connected_accounts(
    db: AsyncSession,
    *,
    settings: Settings,
    owner_user_id: uuid.UUID,
    config_id: str,
    client_business_id: str,
    token: MetaAccessToken,
    accounts: list[InstagramAccount],
) -> int:
    """Encrypt the BISU token and attach all discovered accounts to the authenticated owner."""
    try:
        encrypted = TokenVaultService(settings).encrypt_token(token.access_token)
    except TokenVaultError as exc:
        logger.error(
            "instagram_token_encryption_failed",
            exc_type=type(exc).__name__,
        )
        raise AppException(
            code="TOKEN_VAULT_UNAVAILABLE",
            message="Instagram connection could not be stored securely.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    expires_at = (
        datetime.now(UTC) + timedelta(seconds=token.expires_in)
        if token.expires_in is not None
        else None
    )
    try:
        previous_connection_ids: set[uuid.UUID] = set()
        connection = (
            await db.execute(
                select(InstagramBusinessConnection).where(
                    InstagramBusinessConnection.owner_user_id == owner_user_id,
                    InstagramBusinessConnection.client_business_id == client_business_id,
                )
            )
        ).scalar_one_or_none()
        if connection is None:
            connection = InstagramBusinessConnection(
                owner_user_id=owner_user_id,
                client_business_id=client_business_id,
                config_id=config_id,
                encrypted_access_token=encrypted.ciphertext,
                encryption_key_version=encrypted.key_version,
                token_type=token.token_type,
                expires_at=expires_at,
                connection_status="connected",
                last_connected_at=utc_now(),
            )
            db.add(connection)
            await db.flush()
        else:
            connection.config_id = config_id
            connection.encrypted_access_token = encrypted.ciphertext
            connection.encryption_key_version = encrypted.key_version
            connection.token_type = token.token_type
            connection.expires_at = expires_at
            connection.connection_status = "connected"
            connection.last_connected_at = utc_now()

        for account in accounts:
            social_account = (
                await db.execute(
                    select(SocialAccount).where(
                        SocialAccount.platform == "instagram",
                        SocialAccount.ig_user_id == account.instagram_user_id,
                        SocialAccount.owner_user_id == owner_user_id,
                    )
                )
            ).scalar_one_or_none()
            if social_account is None:
                social_account = SocialAccount(
                    owner_user_id=owner_user_id,
                    platform="instagram",
                    ig_user_id=account.instagram_user_id,
                    username=account.username,
                    connection_status="connected",
                    business_connection_id=connection.id,
                )
                db.add(social_account)
            else:
                if (
                    social_account.business_connection_id is not None
                    and social_account.business_connection_id != connection.id
                ):
                    previous_connection_ids.add(social_account.business_connection_id)
                social_account.username = account.username
                social_account.connection_status = "connected"
                social_account.business_connection_id = connection.id

        await db.flush()
        for previous_connection_id in previous_connection_ids:
            has_accounts = (
                await db.execute(
                    select(SocialAccount.id)
                    .where(SocialAccount.business_connection_id == previous_connection_id)
                    .limit(1)
                )
            ).scalar_one_or_none()
            if has_accounts is None:
                previous_connection = await db.get(
                    InstagramBusinessConnection, previous_connection_id
                )
                if (
                    previous_connection is not None
                    and previous_connection.owner_user_id == owner_user_id
                ):
                    await db.delete(previous_connection)
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        logger.warning(
            "instagram_account_link_conflict",
            owner_id_hash=_hash_uuid(owner_user_id),
            exc_type=type(exc).__name__,
        )
        raise AppException(
            code="INSTAGRAM_ACCOUNT_CONFLICT",
            message="One or more Instagram accounts cannot be connected to this account.",
            status_code=status.HTTP_409_CONFLICT,
        ) from exc
    except SQLAlchemyError as exc:
        await db.rollback()
        logger.error(
            "instagram_connection_persistence_failed",
            owner_id_hash=_hash_uuid(owner_user_id),
            exc_type=type(exc).__name__,
        )
        raise AppException(
            code="INSTAGRAM_CONNECTION_STORAGE_UNAVAILABLE",
            message="Instagram connection could not be saved. Please try again.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    logger.info(
        "instagram_accounts_connected",
        owner_id_hash=_hash_uuid(owner_user_id),
        account_count=len(accounts),
    )
    return len(accounts)


async def disconnect_account(
    db: AsyncSession,
    *,
    owner_user_id: uuid.UUID,
    instagram_user_id: str,
) -> None:
    """Detach one account, remove its per-account token, and clear orphaned BISU tokens."""
    try:
        social_account = (
            await db.execute(
                select(SocialAccount).where(
                    SocialAccount.owner_user_id == owner_user_id,
                    SocialAccount.platform == "instagram",
                    SocialAccount.ig_user_id == instagram_user_id,
                )
            )
        ).scalar_one_or_none()
        if social_account is None:
            await db.rollback()
            return

        connection_id = social_account.business_connection_id
        token = (
            await db.execute(
                select(OAuthToken).where(OAuthToken.social_account_id == social_account.id)
            )
        ).scalar_one_or_none()
        if token is not None:
            await db.delete(token)

        social_account.connection_status = "disconnected"
        social_account.business_connection_id = None
        social_account.last_synced_at = None

        if connection_id is not None:
            remaining_accounts = (
                await db.execute(
                    select(SocialAccount.id).where(
                        SocialAccount.business_connection_id == connection_id,
                    )
                )
            ).scalars().first()
            if remaining_accounts is None:
                connection = await db.get(InstagramBusinessConnection, connection_id)
                if connection is not None and connection.owner_user_id == owner_user_id:
                    await db.delete(connection)
        await db.commit()
    except SQLAlchemyError as exc:
        await db.rollback()
        logger.error(
            "instagram_account_disconnect_failed",
            owner_id_hash=_hash_uuid(owner_user_id),
            exc_type=type(exc).__name__,
        )
        raise AppException(
            code="INSTAGRAM_DISCONNECT_UNAVAILABLE",
            message="Instagram account could not be disconnected. Please try again.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    logger.info("instagram_account_disconnected", owner_id_hash=_hash_uuid(owner_user_id))


async def _load_owner_account_and_token(
    db: AsyncSession,
    *,
    settings: Settings,
    owner_user_id: uuid.UUID,
    instagram_user_id: str,
) -> tuple[SocialAccount, InstagramBusinessConnection, str]:
    social_account = (
        await db.execute(
            select(SocialAccount).where(
                SocialAccount.owner_user_id == owner_user_id,
                SocialAccount.platform == "instagram",
                SocialAccount.ig_user_id == instagram_user_id,
            )
        )
    ).scalar_one_or_none()
    if social_account is None or social_account.business_connection_id is None:
        raise AppException(
            code="INSTAGRAM_ACCOUNT_NOT_FOUND",
            message="Connected Instagram account not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    connection = (
        await db.execute(
            select(InstagramBusinessConnection).where(
                InstagramBusinessConnection.id == social_account.business_connection_id,
                InstagramBusinessConnection.owner_user_id == owner_user_id,
            )
        )
    ).scalar_one_or_none()
    if connection is None:
        raise AppException(
            code="INSTAGRAM_ACCOUNT_NOT_FOUND",
            message="Connected Instagram business token not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    effective_status = effective_account_connection_status(
        social_account.connection_status,
        connection.connection_status,
        connection.expires_at,
    )
    if effective_status != "connected":
        raise AppException(
            code="META_TOKEN_EXPIRED",
            message="Meta authorization is expired or disconnected. Reconnect Instagram.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    try:
        access_token = TokenVaultService(settings).decrypt_token(
            connection.encrypted_access_token
        )
    except TokenVaultError as exc:
        raise AppException(
            code="TOKEN_VAULT_UNAVAILABLE",
            message="Stored Instagram token could not be decrypted.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return social_account, connection, access_token


async def validate_account_token(
    db: AsyncSession,
    *,
    settings: Settings,
    owner_user_id: uuid.UUID,
    instagram_user_id: str,
    oauth_client: InstagramUnifiedLoginClient,
) -> InstagramTokenValidationResponse:
    """Decrypt and validate the owner's stored Meta token against Graph API."""
    social_account, connection, access_token = await _load_owner_account_and_token(
        db,
        settings=settings,
        owner_user_id=owner_user_id,
        instagram_user_id=instagram_user_id,
    )
    is_valid = await oauth_client.validate_token(access_token)
    return InstagramTokenValidationResponse(
        instagram_user_id=social_account.ig_user_id,
        valid=is_valid,
        connection_status="connected" if is_valid else "expired",
        expires_at=connection.expires_at.isoformat() if connection.expires_at else None,
        message=(
            "Stored Meta token is valid."
            if is_valid
            else "Stored Meta token failed Graph API validation."
        ),
    )


async def sync_connected_account_data(
    db: AsyncSession,
    *,
    settings: Settings,
    owner_user_id: uuid.UUID,
    instagram_user_id: str,
    oauth_client: InstagramUnifiedLoginClient,
) -> InstagramGraphSyncResponse:
    """Fetch permitted Graph API profile, media, and insights for a connected account."""
    social_account, _connection, access_token = await _load_owner_account_and_token(
        db,
        settings=settings,
        owner_user_id=owner_user_id,
        instagram_user_id=instagram_user_id,
    )

    graph_profile = await oauth_client.fetch_account_profile(
        access_token, instagram_user_id
    )
    media_items = await oauth_client.fetch_account_media(
        access_token, instagram_user_id
    )
    account_insights = await oauth_client.fetch_account_insights(
        access_token, instagram_user_id
    )

    repo = CreatorRepository(db)
    data_source = (
        await db.execute(
            select(DataSource)
            .where(
                DataSource.source_type == "meta_api",
                DataSource.name == "Meta Instagram Graph API",
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if data_source is None:
        data_source = DataSource(
            source_type="meta_api",
            name="Meta Instagram Graph API",
            license_reference="meta_instagram_graph_api",
            audit_status="verified",
        )
        db.add(data_source)
        await db.flush()
    synced_at = utc_now()
    stored_profile = await repo.upsert_profile(
        owner_user_id=owner_user_id,
        username=graph_profile.username,
        source_type="instagram_api",
        source_id=data_source.id,
        license_reference=data_source.license_reference,
        data_freshness="meta_graph_live",
        collected_at=synced_at,
        social_account_id=social_account.id,
        external_source_ref="META_GRAPH_API",
        display_name=graph_profile.name,
        bio=graph_profile.biography,
        profile_picture_url=graph_profile.profile_picture_url,
        followers_count=graph_profile.followers_count,
        following_count=graph_profile.follows_count,
        media_count=graph_profile.media_count,
    )

    media_insights_synced = 0
    for item in media_items:
        dedup_key = f"ig_api:{item.external_media_id}"
        published_at = _parse_graph_timestamp(item.timestamp, fallback=synced_at)
        hashtags = (
            list(dict.fromkeys(_HASHTAG_RE.findall(item.caption)))
            if item.caption
            else []
        )

        existing_media = (
            await db.execute(
                select(CreatorMedia).where(
                    CreatorMedia.creator_profile_id == stored_profile.id,
                    CreatorMedia.source_type == "instagram_api",
                    CreatorMedia.dedup_key == dedup_key,
                )
            )
        ).scalar_one_or_none()

        if existing_media is None:
            media_row = CreatorMedia(
                owner_user_id=owner_user_id,
                creator_profile_id=stored_profile.id,
                external_media_id=item.external_media_id,
                dedup_key=dedup_key,
                media_type=item.media_type,
                media_product_type=item.media_product_type,
                caption=item.caption,
                hashtags=hashtags,
                permalink=item.permalink,
                published_at=published_at,
                source_type="instagram_api",
                source_id=data_source.id,
                external_source_ref="META_GRAPH_API",
                collected_at=synced_at,
                license_reference=data_source.license_reference,
                data_freshness="meta_graph_live",
            )
            db.add(media_row)
            await db.flush()
        else:
            media_row = existing_media
            media_row.caption = item.caption
            media_row.hashtags = hashtags
            media_row.permalink = item.permalink
            media_row.collected_at = synced_at

        insights = await oauth_client.fetch_media_insights(
            access_token, item.external_media_id
        )
        if insights:
            media_insights_synced += 1

        existing_metrics = (
            await db.execute(
                select(MediaMetrics).where(MediaMetrics.media_id == media_row.id)
            )
        ).scalar_one_or_none()
        reach_val = insights.get("reach")
        saved_val = insights.get("saved")
        shares_val = insights.get("shares")
        if existing_metrics is None:
            db.add(
                MediaMetrics(
                    owner_user_id=owner_user_id,
                    media_id=media_row.id,
                    likes=item.like_count,
                    comments=item.comments_count,
                    reach=reach_val,
                    saves=saved_val,
                    shares=shares_val,
                    source_type="instagram_api",
                    source_id=data_source.id,
                    external_source_ref="META_GRAPH_API",
                    collected_at=synced_at,
                    license_reference=data_source.license_reference,
                    data_freshness="meta_graph_live",
                )
            )
        else:
            existing_metrics.likes = item.like_count
            existing_metrics.comments = item.comments_count
            if reach_val is not None:
                existing_metrics.reach = reach_val
            if saved_val is not None:
                existing_metrics.saves = saved_val
            if shares_val is not None:
                existing_metrics.shares = shares_val
            existing_metrics.collected_at = synced_at

    social_account.username = graph_profile.username
    social_account.last_synced_at = synced_at
    await db.commit()

    return InstagramGraphSyncResponse(
        instagram_user_id=social_account.ig_user_id,
        username=graph_profile.username,
        creator_profile_id=stored_profile.id,
        media_synced_count=len(media_items),
        account_insights_available=bool(account_insights),
        media_insights_synced_count=media_insights_synced,
        last_synced_at=synced_at.isoformat(),
    )


def _parse_graph_timestamp(value: str | None, *, fallback: datetime) -> datetime:
    if not value:
        return fallback
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    except ValueError:
        return fallback


def _hash_uuid(value: uuid.UUID) -> str:
    """Return a stable, non-reversible audit identifier."""
    return hashlib.sha256(value.bytes).hexdigest()[:16]
