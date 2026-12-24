"""Managed Redis client factory, connection pool configuration, and health probe."""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast
from urllib.parse import urlparse, urlunparse

from redis.asyncio import Redis
from redis.asyncio import from_url as redis_from_url
from redis.exceptions import RedisError

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class RedisPoolSettings:
    """Explicit timeout and keepalive defaults for Redis runtime pools."""

    socket_connect_timeout: float = 2.0
    socket_timeout: float = 2.0
    health_check_interval: int = 30
    retry_on_timeout: bool = True
    max_connections: int = 20


def _normalize_local_redis_url(redis_url: str) -> str:
    """Resolve `localhost` to IPv4 `127.0.0.1` for local non-TLS Redis.

    On Windows, `localhost` resolves to `::1` first and stalls `asyncio`
    connections when Docker binds Redis strictly to `127.0.0.1`.
    """
    parsed = urlparse(redis_url)
    if parsed.scheme != "redis" or parsed.hostname != "localhost":
        return redis_url
    netloc = parsed.netloc.replace("localhost", "127.0.0.1", 1)
    return urlunparse(parsed._replace(netloc=netloc))


def build_redis_client(
    redis_url: str,
    *,
    pool_settings: RedisPoolSettings | None = None,
) -> Redis:
    """Create an async Redis client with bounded timeouts, pooling, and health checks."""
    cfg = pool_settings or RedisPoolSettings()
    normalized_url = _normalize_local_redis_url(redis_url)
    return cast(
        Redis,
        redis_from_url(
            normalized_url,
            socket_connect_timeout=cfg.socket_connect_timeout,
            socket_timeout=cfg.socket_timeout,
            health_check_interval=cfg.health_check_interval,
            retry_on_timeout=cfg.retry_on_timeout,
            max_connections=cfg.max_connections,
            decode_responses=False,
        ),
    )


async def ping_redis(redis_url: str, *, client: Redis | None = None) -> bool:
    """Verify Redis connectivity via PING without leaking credentials on failure."""
    owns_client = client is None
    target = client or build_redis_client(redis_url)
    try:
        pong = await target.ping()
        return bool(pong)
    except (RedisError, TimeoutError, OSError) as exc:
        logger.warning("redis_ping_failed", exc_type=type(exc).__name__)
        raise
    finally:
        if owns_client:
            await target.aclose()


def build_settings_redis_client(settings: Settings) -> Redis:
    """Instantiate a pooled Redis client from active Settings."""
    return build_redis_client(settings.redis_url)
