"""Sliding-window authentication rate limiter backed by Redis or in-memory store."""

from __future__ import annotations

import hashlib
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Protocol

from fastapi import status
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.exceptions import AppException
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class RateLimitPolicy:
    """Endpoint sliding-window rate limit specification."""

    name: str
    limit: int
    window_seconds: int


AUTH_RATE_POLICIES: dict[str, RateLimitPolicy] = {
    "signup": RateLimitPolicy(name="signup", limit=5, window_seconds=900),
    "login": RateLimitPolicy(name="login", limit=10, window_seconds=900),
    "login_account": RateLimitPolicy(name="login_account", limit=20, window_seconds=900),
    "forgot_password": RateLimitPolicy(name="forgot_password", limit=5, window_seconds=900),
    "forgot_password_ip": RateLimitPolicy(name="forgot_password_ip", limit=20, window_seconds=900),
    "resend_verification": RateLimitPolicy(
        name="resend_verification", limit=5, window_seconds=900
    ),
    "resend_verification_ip": RateLimitPolicy(
        name="resend_verification_ip", limit=20, window_seconds=900
    ),
    "reset_password": RateLimitPolicy(name="reset_password", limit=5, window_seconds=900),
    "google_callback": RateLimitPolicy(name="google_callback", limit=20, window_seconds=900),
    "google_link": RateLimitPolicy(name="google_link", limit=5, window_seconds=900),
    "instagram_oauth_callback": RateLimitPolicy(
        name="instagram_oauth_callback", limit=20, window_seconds=900
    ),
    "instagram_oauth_start": RateLimitPolicy(
        name="instagram_oauth_start", limit=5, window_seconds=900
    ),
    "refresh": RateLimitPolicy(name="refresh", limit=30, window_seconds=300),
}


class RateLimitStore(Protocol):
    """Storage contract for atomic sliding-window request counters."""

    async def check_and_increment(
        self, key: str, limit: int, window_seconds: int, now_ts: float
    ) -> tuple[bool, int]:
        """Record an attempt and return `(allowed, retry_after_seconds)`."""


class InMemoryRateLimitStore:
    """Thread-local/single-process sliding-window rate limiter store for unit tests."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    async def check_and_increment(
        self, key: str, limit: int, window_seconds: int, now_ts: float
    ) -> tuple[bool, int]:
        bucket = self._buckets[key]
        cutoff = now_ts - window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= limit:
            retry_after = max(1, int(bucket[0] + window_seconds - now_ts) + 1)
            return False, retry_after

        bucket.append(now_ts)
        return True, 0


class RedisRateLimitStore:
    """Sorted-set sliding-window rate limiter backed by Redis."""

    def __init__(self, redis_client: Redis) -> None:
        self._redis = redis_client

    async def check_and_increment(
        self, key: str, limit: int, window_seconds: int, now_ts: float
    ) -> tuple[bool, int]:
        cutoff = now_ts - window_seconds
        member = f"{now_ts:.6f}:{uuid.uuid4().hex}"
        try:
            async with self._redis.pipeline(transaction=True) as pipe:
                pipe.zremrangebyscore(key, "-inf", cutoff)
                pipe.zcard(key)
                _, current_count = await pipe.execute()

            if int(current_count) >= limit:
                oldest = await self._redis.zrange(key, 0, 0, withscores=True)
                if oldest:
                    oldest_ts = float(oldest[0][1])
                    retry_after = max(1, int(oldest_ts + window_seconds - now_ts) + 1)
                else:
                    retry_after = window_seconds
                return False, retry_after

            async with self._redis.pipeline(transaction=True) as pipe:
                pipe.zadd(key, {member: now_ts})
                pipe.expire(key, window_seconds + 10)
                await pipe.execute()
            return True, 0
        except (RedisError, TimeoutError, OSError) as exc:
            logger.error("rate_limiter_redis_unavailable", exc_type=type(exc).__name__)
            raise AppException(
                code="RATE_LIMITER_UNAVAILABLE",
                message="Authentication rate limiting is temporarily unavailable.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc


def _hash_subject(subject: str) -> str:
    return hashlib.sha256(subject.strip().lower().encode("utf-8")).hexdigest()[:32]


class AuthRateLimiter:
    """Enforces per-action sliding-window rate limits without leaking identifiers in logs."""

    def __init__(
        self,
        store: RateLimitStore,
        policies: dict[str, RateLimitPolicy] | None = None,
    ) -> None:
        self._store = store
        self._policies = {**AUTH_RATE_POLICIES, **(policies or {})}

    async def enforce(self, action: str, subject: str, *, now_ts: float | None = None) -> None:
        """Consume a request slot or raise 429 RATE_LIMITED when quota is exceeded."""
        policy = self._policies.get(action)
        if policy is None:
            raise ValueError(f"Unknown auth rate limit policy '{action}'.")

        ts = now_ts if now_ts is not None else time.time()
        bucket_key = f"auth_rl:{policy.name}:{_hash_subject(subject)}"
        allowed, retry_after = await self._store.check_and_increment(
            key=bucket_key,
            limit=policy.limit,
            window_seconds=policy.window_seconds,
            now_ts=ts,
        )
        if not allowed:
            logger.warning(
                "auth_rate_limited",
                action=policy.name,
                retry_after_seconds=retry_after,
            )
            raise AppException(
                code="RATE_LIMITED",
                message="Too many authentication attempts. Please try again later.",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                details={"retry_after_seconds": retry_after},
            )
