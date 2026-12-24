"""Single-use OAuth state and PKCE verifier storage backed by Redis GETDEL."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict, dataclass
from typing import Literal, Protocol

from fastapi import status
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.exceptions import AppException
from app.core.logging import get_logger

logger = get_logger(__name__)

_DEFAULT_NEXT_PATH = "/dashboard"


@dataclass(frozen=True)
class OAuthStateBundle:
    """Server-side ephemeral OAuth state, optionally bound to a platform user."""

    mode: Literal["login", "account_link"]
    code_verifier: str | None
    nonce: str | None
    next_path: str
    expires_at_ts: float
    owner_user_id: str | None = None


def sanitize_next_path(raw_next: str | None) -> str:
    """Allow only safe app-relative paths (reject protocol-relative or external URLs)."""
    if not raw_next:
        return _DEFAULT_NEXT_PATH
    cleaned = raw_next.strip()
    if (
        not cleaned.startswith("/")
        or cleaned.startswith("//")
        or cleaned.startswith("/\\")
        or "\\" in cleaned
        or "\r" in cleaned
        or "\n" in cleaned
    ):
        return _DEFAULT_NEXT_PATH
    return cleaned


def _state_storage_key(state: str, namespace: Literal["google", "instagram"] = "google") -> str:
    digest = hashlib.sha256(state.encode("utf-8")).hexdigest()
    return f"oauth_state:{namespace}:{digest}"


class OAuthStateStore(Protocol):
    """Single-use expiring state store for OAuth login-CSRF and PKCE verification."""

    async def save_state(
        self,
        state: str,
        bundle: OAuthStateBundle,
        ttl_seconds: int = 600,
        *,
        namespace: Literal["google", "instagram"] = "google",
    ) -> None:
        """Persist OAuth state bundle for a short TTL window."""

    async def pop_state(
        self, state: str, *, namespace: Literal["google", "instagram"] = "google"
    ) -> OAuthStateBundle | None:
        """Atomically fetch and delete the OAuth state bundle, returning None if absent/expired."""


class InMemoryOAuthStateStore:
    """Single-process single-use OAuth state store for deterministic tests."""

    def __init__(self) -> None:
        self._items: dict[str, str] = {}

    async def save_state(
        self,
        state: str,
        bundle: OAuthStateBundle,
        ttl_seconds: int = 600,
        *,
        namespace: Literal["google", "instagram"] = "google",
    ) -> None:
        _ = ttl_seconds
        self._items[_state_storage_key(state, namespace)] = json.dumps(asdict(bundle))

    async def pop_state(
        self, state: str, *, namespace: Literal["google", "instagram"] = "google"
    ) -> OAuthStateBundle | None:
        raw = self._items.pop(_state_storage_key(state, namespace), None)
        if raw is None:
            return None
        parsed = json.loads(raw)
        bundle = OAuthStateBundle(**parsed)
        if bundle.expires_at_ts <= time.time():
            return None
        return bundle


class RedisOAuthStateStore:
    """Production single-use OAuth state store using atomic Redis SET EX + GETDEL."""

    def __init__(self, redis_client: Redis) -> None:
        self._redis = redis_client

    async def save_state(
        self,
        state: str,
        bundle: OAuthStateBundle,
        ttl_seconds: int = 600,
        *,
        namespace: Literal["google", "instagram"] = "google",
    ) -> None:
        key = _state_storage_key(state, namespace)
        try:
            await self._redis.set(key, json.dumps(asdict(bundle)), ex=ttl_seconds)
        except (RedisError, TimeoutError, OSError) as exc:
            logger.error("oauth_state_redis_save_failed", exc_type=type(exc).__name__)
            raise AppException(
                code="OAUTH_STATE_UNAVAILABLE",
                message="Authentication state storage is temporarily unavailable.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc

    async def pop_state(
        self, state: str, *, namespace: Literal["google", "instagram"] = "google"
    ) -> OAuthStateBundle | None:
        key = _state_storage_key(state, namespace)
        try:
            raw = await self._redis.getdel(key)
        except (RedisError, TimeoutError, OSError) as exc:
            logger.error("oauth_state_redis_pop_failed", exc_type=type(exc).__name__)
            raise AppException(
                code="OAUTH_STATE_UNAVAILABLE",
                message="Authentication state storage is temporarily unavailable.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc

        if raw is None:
            return None
        try:
            text_val = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
            parsed = json.loads(text_val)
            bundle = OAuthStateBundle(**parsed)
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError, KeyError, ValueError):
            logger.warning("oauth_state_payload_corrupted")
            return None
        if bundle.expires_at_ts <= time.time():
            return None
        return bundle
