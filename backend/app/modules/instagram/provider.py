"""Facebook Login for Business Unified Login client for Instagram account discovery."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.logging import get_logger

logger = get_logger(__name__)

_FACEBOOK_OAUTH_URL = "https://www.facebook.com/dialog/oauth"
_GRAPH_API_ROOT = "https://graph.facebook.com"
_REQUEST_TIMEOUT_SECONDS = 10.0
_MAX_TOKEN_LIFETIME_SECONDS = int(timedelta(days=3650).total_seconds())
_PERMISSION_ERROR_CODES = frozenset({3, 10})


@dataclass(frozen=True)
class MetaAccessToken:
    """Short-lived server-side Meta token material; never serialize to an API response."""

    access_token: str
    token_type: str
    expires_in: int | None

    def __repr__(self) -> str:
        return "MetaAccessToken(access_token='[REDACTED]', token_type='[REDACTED]', expires_in=...)"


@dataclass(frozen=True)
class InstagramAccount:
    """Instagram account identity returned by the Unified Login discovery endpoint."""

    instagram_user_id: str
    username: str


@dataclass(frozen=True)
class InstagramGraphProfile:
    """Normalized Instagram Graph API profile fields."""

    instagram_user_id: str
    username: str
    name: str | None
    biography: str | None
    profile_picture_url: str | None
    followers_count: int | None
    follows_count: int | None
    media_count: int | None


@dataclass(frozen=True)
class InstagramGraphMediaItem:
    """Normalized Instagram Graph API media item."""

    external_media_id: str
    caption: str | None
    media_type: str
    media_product_type: str | None
    permalink: str | None
    timestamp: str | None
    like_count: int | None
    comments_count: int | None


class InstagramUnifiedLoginClient:
    """Calls only the Facebook Login for Business Unified Login endpoints."""

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._http_client = http_client

    def _required_settings(self) -> tuple[str, str, str, str, str]:
        def required(value: str | None) -> str:
            if not value or not value.strip():
                raise AppException(
                    code="INSTAGRAM_OAUTH_UNAVAILABLE",
                    message="Instagram account connection is not configured.",
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            return value.strip()

        return (
            required(self._settings.meta_app_id),
            required(self._settings.meta_app_secret),
            required(self._settings.meta_login_config_id),
            required(self._settings.meta_redirect_uri),
            required(self._settings.instagram_api_version),
        )

    def build_authorization_url(self, state: str) -> str:
        """Create a Facebook Login for Business URL using the configured login config ID."""
        app_id, _, config_id, redirect_uri, _ = self._required_settings()
        query = urlencode(
            {
                "client_id": app_id,
                "config_id": config_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "state": state,
            }
        )
        return f"{_FACEBOOK_OAUTH_URL}?{query}"

    async def exchange_code(self, code: str) -> MetaAccessToken:
        """Exchange an authorization code server-side through the Graph API token endpoint."""
        app_id, app_secret, _, redirect_uri, api_version = self._required_settings()
        payload = await self._request_json(
            f"/{api_version}/oauth/access_token",
            params={
                "client_id": app_id,
                "client_secret": app_secret,
                "code": code,
                "redirect_uri": redirect_uri,
            },
            endpoint_name="oauth_access_token",
        )
        access_token = payload.get("access_token")
        if (
            not isinstance(access_token, str)
            or not access_token.strip()
            or len(access_token) > 8192
        ):
            raise self._invalid_provider_response("oauth_access_token")

        raw_token_type = payload.get("token_type", "bearer")
        if (
            not isinstance(raw_token_type, str)
            or not raw_token_type.strip()
            or len(raw_token_type) > 32
        ):
            raise self._invalid_provider_response("oauth_access_token")

        expires_in: int | None = None
        raw_expires_in = payload.get("expires_in")
        if raw_expires_in is not None:
            if (
                isinstance(raw_expires_in, bool)
                or not isinstance(raw_expires_in, int)
                or not 1 <= raw_expires_in <= _MAX_TOKEN_LIFETIME_SECONDS
            ):
                raise self._invalid_provider_response("oauth_access_token")
            expires_in = raw_expires_in

        return MetaAccessToken(
            access_token=access_token.strip(),
            token_type=raw_token_type.strip().lower(),
            expires_in=expires_in,
        )

    async def discover_accounts(
        self, access_token: str
    ) -> tuple[str, list[InstagramAccount]]:
        """Resolve the client business and every assigned Instagram account."""
        _, _, _, _, api_version = self._required_settings()
        business = await self._request_json(
            f"/{api_version}/me",
            params={"fields": "client_business_id", "access_token": access_token},
            endpoint_name="client_business",
        )
        business_id = business.get("client_business_id")
        if (
            not isinstance(business_id, str)
            or not business_id.strip()
            or len(business_id) > 128
        ):
            raise self._invalid_provider_response("client_business")

        accounts: list[InstagramAccount] = []
        seen_ids: set[str] = set()
        after_cursor: str | None = None
        seen_cursors: set[str] = set()
        while True:
            params: dict[str, str] = {
                "fields": "id,username",
                "access_token": access_token,
            }
            if after_cursor is not None:
                params["after"] = after_cursor
            page = await self._request_json(
                f"/{api_version}/me/assigned_instagram_accounts",
                params=params,
                endpoint_name="assigned_instagram_accounts",
            )
            data = page.get("data")
            if not isinstance(data, list):
                raise self._invalid_provider_response("assigned_instagram_accounts")
            for item in data:
                if not isinstance(item, dict):
                    raise self._invalid_provider_response("assigned_instagram_accounts")
                account_id = item.get("id")
                username = item.get("username")
                if (
                    not isinstance(account_id, str)
                    or not account_id.strip()
                    or len(account_id) > 128
                    or not isinstance(username, str)
                    or not username.strip()
                    or len(username) > 128
                ):
                    raise self._invalid_provider_response("assigned_instagram_accounts")
                cleaned_id = account_id.strip()
                if cleaned_id not in seen_ids:
                    accounts.append(
                        InstagramAccount(
                            instagram_user_id=cleaned_id,
                            username=username.strip(),
                        )
                    )
                    seen_ids.add(cleaned_id)

            paging = page.get("paging")
            if not isinstance(paging, dict) or not paging.get("next"):
                break
            cursors = paging.get("cursors")
            cursor = cursors.get("after") if isinstance(cursors, dict) else None
            if not isinstance(cursor, str) or not cursor or cursor in seen_cursors:
                raise self._invalid_provider_response("assigned_instagram_accounts")
            seen_cursors.add(cursor)
            after_cursor = cursor

        if not accounts:
            raise AppException(
                code="INSTAGRAM_ACCOUNT_NOT_FOUND",
                message="No Instagram accounts are available to connect.",
                status_code=status.HTTP_409_CONFLICT,
            )
        return business_id.strip(), accounts

    async def validate_token(self, access_token: str) -> bool:
        """Verify token validity against the Graph API without logging token material."""
        _, _, _, _, api_version = self._required_settings()
        payload = await self._request_json(
            f"/{api_version}/me",
            params={"fields": "id", "access_token": access_token},
            endpoint_name="token_validation",
        )
        return isinstance(payload.get("id"), str) and bool(payload["id"].strip())

    async def fetch_account_profile(
        self,
        access_token: str,
        instagram_user_id: str,
    ) -> InstagramGraphProfile:
        """Fetch permitted Instagram Graph API profile metadata."""
        _, _, _, _, api_version = self._required_settings()
        payload = await self._request_json(
            f"/{api_version}/{instagram_user_id}",
            params={
                "fields": (
                    "id,username,name,biography,profile_picture_url,"
                    "followers_count,follows_count,media_count"
                ),
                "access_token": access_token,
            },
            endpoint_name="ig_profile",
        )
        username = payload.get("username")
        if not isinstance(username, str) or not username.strip():
            raise self._invalid_provider_response("ig_profile")

        return InstagramGraphProfile(
            instagram_user_id=str(payload.get("id") or instagram_user_id),
            username=username.strip(),
            name=payload.get("name") if isinstance(payload.get("name"), str) else None,
            biography=(
                payload.get("biography")
                if isinstance(payload.get("biography"), str)
                else None
            ),
            profile_picture_url=(
                payload.get("profile_picture_url")
                if isinstance(payload.get("profile_picture_url"), str)
                else None
            ),
            followers_count=_opt_non_neg_int(payload.get("followers_count")),
            follows_count=_opt_non_neg_int(payload.get("follows_count")),
            media_count=_opt_non_neg_int(payload.get("media_count")),
        )

    async def fetch_account_media(
        self,
        access_token: str,
        instagram_user_id: str,
        *,
        limit: int = 12,
    ) -> list[InstagramGraphMediaItem]:
        """Fetch recent authorized media items from the Instagram Graph API."""
        _, _, _, _, api_version = self._required_settings()
        payload = await self._request_json(
            f"/{api_version}/{instagram_user_id}/media",
            params={
                "fields": (
                    "id,caption,media_type,media_product_type,"
                    "permalink,timestamp,like_count,comments_count"
                ),
                "limit": str(limit),
                "access_token": access_token,
            },
            endpoint_name="ig_media",
        )
        data = payload.get("data")
        if not isinstance(data, list):
            raise self._invalid_provider_response("ig_media")

        items: list[InstagramGraphMediaItem] = []
        for raw in data:
            if not isinstance(raw, dict):
                continue
            media_id = raw.get("id")
            if not isinstance(media_id, str) or not media_id.strip():
                continue
            raw_type = str(raw.get("media_type") or "IMAGE").upper()
            media_type = (
                raw_type
                if raw_type in {"IMAGE", "VIDEO", "CAROUSEL_ALBUM"}
                else "IMAGE"
            )
            raw_product = raw.get("media_product_type")
            product_type = (
                str(raw_product).upper()
                if isinstance(raw_product, str)
                and str(raw_product).upper() in {"FEED", "REELS", "STORY", "AD"}
                else None
            )
            items.append(
                InstagramGraphMediaItem(
                    external_media_id=media_id.strip(),
                    caption=raw.get("caption") if isinstance(raw.get("caption"), str) else None,
                    media_type=media_type,
                    media_product_type=product_type,
                    permalink=(
                        raw.get("permalink") if isinstance(raw.get("permalink"), str) else None
                    ),
                    timestamp=(
                        raw.get("timestamp") if isinstance(raw.get("timestamp"), str) else None
                    ),
                    like_count=_opt_non_neg_int(raw.get("like_count")),
                    comments_count=_opt_non_neg_int(raw.get("comments_count")),
                )
            )
        return items

    async def fetch_media_insights(
        self,
        access_token: str,
        media_id: str,
    ) -> dict[str, int | None]:
        """Fetch permitted media-level insights; returns empty dict if permission denied."""
        _, _, _, _, api_version = self._required_settings()
        try:
            payload = await self._request_json(
                f"/{api_version}/{media_id}/insights",
                params={"metric": "reach,saved,shares", "access_token": access_token},
                endpoint_name="ig_media_insights",
            )
        except AppException as exc:
            if exc.code in {"META_PERMISSION_REQUIRED", "META_PROVIDER_ERROR"}:
                return {}
            raise

        data = payload.get("data")
        if not isinstance(data, list):
            return {}
        metrics: dict[str, int | None] = {}
        for entry in data:
            if not isinstance(entry, dict):
                continue
            name = entry.get("name")
            values = entry.get("values")
            if isinstance(name, str) and isinstance(values, list) and values:
                val = values[0].get("value") if isinstance(values[0], dict) else None
                metrics[name] = _opt_non_neg_int(val)
        return metrics

    async def fetch_account_insights(
        self,
        access_token: str,
        instagram_user_id: str,
    ) -> dict[str, int | None]:
        """Fetch permitted account-level daily insights; returns empty dict if unavailable."""
        _, _, _, _, api_version = self._required_settings()
        try:
            payload = await self._request_json(
                f"/{api_version}/{instagram_user_id}/insights",
                params={
                    "metric": "reach,profile_views",
                    "period": "day",
                    "access_token": access_token,
                },
                endpoint_name="ig_account_insights",
            )
        except AppException as exc:
            if exc.code in {"META_PERMISSION_REQUIRED", "META_PROVIDER_ERROR"}:
                return {}
            raise

        data = payload.get("data")
        if not isinstance(data, list):
            return {}
        metrics: dict[str, int | None] = {}
        for entry in data:
            if not isinstance(entry, dict):
                continue
            name = entry.get("name")
            values = entry.get("values")
            if isinstance(name, str) and isinstance(values, list) and values:
                latest = values[-1]
                val = latest.get("value") if isinstance(latest, dict) else None
                metrics[name] = _opt_non_neg_int(val)
        return metrics

    async def _request_json(
        self,
        path: str,
        *,
        params: dict[str, str],
        endpoint_name: str,
    ) -> dict[str, Any]:
        url = f"{_GRAPH_API_ROOT}{path}"
        try:
            if self._http_client is not None:
                response = await self._http_client.get(
                    url,
                    params=params,
                    timeout=_REQUEST_TIMEOUT_SECONDS,
                )
            else:
                async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
                    response = await client.get(url, params=params)
        except httpx.TimeoutException as exc:
            logger.warning(
                "meta_graph_request_timeout",
                endpoint=endpoint_name,
                exc_type=type(exc).__name__,
            )
            raise AppException(
                code="META_PROVIDER_TIMEOUT",
                message="Meta could not be reached in time. Please try again.",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            ) from exc
        except httpx.TransportError as exc:
            logger.warning(
                "meta_graph_request_failed",
                endpoint=endpoint_name,
                exc_type=type(exc).__name__,
            )
            raise AppException(
                code="META_PROVIDER_UNAVAILABLE",
                message="Meta is temporarily unavailable. Please try again.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        if response.status_code >= 400:
            provider_error = self._provider_error(response)
            logger.warning(
                "meta_graph_response_failed",
                endpoint=endpoint_name,
                http_status=response.status_code,
                provider_error_code=provider_error,
            )
            if provider_error == 190:
                raise AppException(
                    code="META_TOKEN_EXPIRED",
                    message=(
                        "Meta authorization is expired or no longer valid. "
                        "Reconnect Instagram."
                    ),
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )
            if provider_error in _PERMISSION_ERROR_CODES or (
                provider_error is not None and 200 <= provider_error <= 299
            ):
                raise AppException(
                    code="META_PERMISSION_REQUIRED",
                    message=(
                        "Meta denied a required permission. Check the permissions and access "
                        "level selected for the Unified Login configuration."
                    ),
                    status_code=status.HTTP_403_FORBIDDEN,
                )
            is_rate_limited = response.status_code == 429 or provider_error in {
                4,
                17,
                32,
                613,
            }
            raise AppException(
                code="META_RATE_LIMITED" if is_rate_limited else "META_PROVIDER_ERROR",
                message=(
                    "Meta is temporarily rate limiting requests. Please try again later."
                    if is_rate_limited
                    else "Meta could not complete the Instagram connection request."
                ),
                status_code=(
                    status.HTTP_503_SERVICE_UNAVAILABLE
                    if is_rate_limited
                    else status.HTTP_502_BAD_GATEWAY
                ),
            )

        try:
            payload = response.json()
        except (ValueError, TypeError) as exc:
            raise self._invalid_provider_response(endpoint_name) from exc
        if not isinstance(payload, dict):
            raise self._invalid_provider_response(endpoint_name)
        return payload

    @staticmethod
    def _provider_error(response: httpx.Response) -> int | None:
        try:
            payload = response.json()
        except (ValueError, TypeError):
            return None
        if not isinstance(payload, dict):
            return None
        error = payload.get("error")
        if not isinstance(error, dict):
            return None
        code = error.get("code")
        return code if isinstance(code, int) and not isinstance(code, bool) else None

    @staticmethod
    def _invalid_provider_response(endpoint_name: str) -> AppException:
        logger.warning("meta_graph_response_invalid", endpoint=endpoint_name)
        return AppException(
            code="META_PROVIDER_RESPONSE_INVALID",
            message="Meta returned an invalid response for the Instagram connection.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )


def _opt_non_neg_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value >= 0:
        return value
    return None
