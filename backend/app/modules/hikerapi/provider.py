"""HTTP provider for the optional HikerAPI public Instagram data service."""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import status
from pydantic import ValidationError

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.modules.hikerapi.schemas import HikerAPIBalance, HikerAPIPublicProfile

logger = get_logger(__name__)

_REQUEST_TIMEOUT_SECONDS = 10.0


class HikerAPIProvider:
    """Send authenticated HikerAPI requests without exposing token material."""

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._http_client = http_client

    @property
    def is_configured(self) -> bool:
        """Return whether a server-side HikerAPI token is configured."""
        return bool(self._settings.hikerapi_token)

    async def get_balance(self) -> HikerAPIBalance:
        """Fetch account balance from GET /sys/balance."""
        payload = await self._request_json(
            "/sys/balance",
            endpoint_name="balance",
            not_found_code="HIKERAPI_BALANCE_ENDPOINT_NOT_FOUND",
        )
        try:
            return HikerAPIBalance.model_validate(payload)
        except ValidationError as exc:
            raise self._invalid_response("balance") from exc

    async def get_public_profile(self, username: str) -> HikerAPIPublicProfile:
        """Fetch a public profile from GET /v1/user/by/username."""
        payload = await self._request_json(
            "/v1/user/by/username",
            endpoint_name="public_profile",
            params={"username": username},
            not_found_code="HIKERAPI_PROFILE_NOT_FOUND",
        )
        payload = {**payload, "username": payload.get("username") or username}
        try:
            return HikerAPIPublicProfile.model_validate(payload)
        except ValidationError as exc:
            raise self._invalid_response("public_profile") from exc

    async def get_user_medias(self, user_id: str) -> list[dict[str, Any]]:
        """Fetch recent public media items from GET /v1/user/medias."""
        raw = await self._request_any(
            "/v1/user/medias",
            endpoint_name="user_medias",
            params={"user_id": user_id},
            not_found_code="HIKERAPI_PROFILE_NOT_FOUND",
        )
        if isinstance(raw, list):
            return [item for item in raw if isinstance(item, dict)]
        if isinstance(raw, dict):
            nested = raw.get("items") or (
                raw.get("response", {}).get("items")
                if isinstance(raw.get("response"), dict)
                else None
            )
            if isinstance(nested, list):
                return [item for item in nested if isinstance(item, dict)]
        raise self._invalid_response("user_medias")

    async def _request_json(
        self,
        path: str,
        *,
        endpoint_name: str,
        params: dict[str, str] | None = None,
        not_found_code: str,
    ) -> dict[str, Any]:
        payload = await self._request_any(
            path,
            endpoint_name=endpoint_name,
            params=params,
            not_found_code=not_found_code,
        )
        if not isinstance(payload, dict):
            raise self._invalid_response(endpoint_name)
        return payload

    async def _request_any(
        self,
        path: str,
        *,
        endpoint_name: str,
        params: dict[str, str] | None = None,
        not_found_code: str,
    ) -> Any:
        token = self._required_token()
        url = f"{self._settings.hikerapi_base_url.rstrip('/')}{path}"
        headers = {"x-access-key": token}
        try:
            if self._http_client is not None:
                response = await self._http_client.get(
                    url,
                    headers=headers,
                    params=params,
                    timeout=_REQUEST_TIMEOUT_SECONDS,
                )
            else:
                async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS) as client:
                    response = await client.get(
                        url,
                        headers=headers,
                        params=params,
                    )
        except httpx.TimeoutException as exc:
            logger.warning("hikerapi_request_timeout", endpoint=endpoint_name)
            raise AppException(
                code="HIKERAPI_TIMEOUT",
                message="HikerAPI could not be reached in time. Please try again.",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            ) from exc
        except httpx.TransportError as exc:
            logger.warning("hikerapi_request_failed", endpoint=endpoint_name)
            raise AppException(
                code="HIKERAPI_UNAVAILABLE",
                message="HikerAPI is temporarily unavailable. Please try again.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        if response.status_code >= 400:
            logger.warning(
                "hikerapi_response_failed",
                endpoint=endpoint_name,
                http_status=response.status_code,
            )
            if response.status_code == 401:
                raise AppException(
                    code="HIKERAPI_AUTHENTICATION_FAILED",
                    message="HikerAPI authentication failed.",
                    status_code=status.HTTP_502_BAD_GATEWAY,
                )
            if response.status_code == 402:
                raise AppException(
                    code="HIKERAPI_INSUFFICIENT_BALANCE",
                    message="HikerAPI account balance is insufficient.",
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            if response.status_code == 403:
                raise AppException(
                    code="HIKERAPI_PERMISSION_DENIED",
                    message="HikerAPI denied the request.",
                    status_code=status.HTTP_502_BAD_GATEWAY,
                )
            if response.status_code == 404:
                profile_not_found = not_found_code == "HIKERAPI_PROFILE_NOT_FOUND"
                raise AppException(
                    code=not_found_code,
                    message=(
                        "The requested public Instagram profile was not found."
                        if profile_not_found
                        else "HikerAPI balance endpoint is unavailable."
                    ),
                    status_code=(
                        status.HTTP_404_NOT_FOUND
                        if profile_not_found
                        else status.HTTP_502_BAD_GATEWAY
                    ),
                )
            if response.status_code == 429:
                raise AppException(
                    code="HIKERAPI_RATE_LIMITED",
                    message="HikerAPI is temporarily rate limited. Please try again.",
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            raise AppException(
                code="HIKERAPI_PROVIDER_ERROR",
                message="HikerAPI could not complete the request.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )

        try:
            return response.json()
        except (ValueError, TypeError) as exc:
            raise self._invalid_response(endpoint_name) from exc

    def _required_token(self) -> str:
        token = (self._settings.hikerapi_token or "").strip()
        if not token:
            raise AppException(
                code="HIKERAPI_NOT_CONFIGURED",
                message="HikerAPI is not configured on this server.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return token

    @staticmethod
    def _invalid_response(endpoint_name: str) -> AppException:
        logger.warning("hikerapi_response_invalid", endpoint=endpoint_name)
        return AppException(
            code="HIKERAPI_INVALID_RESPONSE",
            message="HikerAPI returned an invalid response.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )
