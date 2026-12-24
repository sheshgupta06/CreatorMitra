"""Single-use SHA-256 verification and password-reset token service."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

TokenType = Literal["email_verification", "password_reset"]


@dataclass(frozen=True)
class IssuedToken:
    """Issued verification/reset token metadata carrying raw token only in memory."""

    token_id: uuid.UUID
    raw_token: str
    expires_at: datetime


@dataclass(frozen=True)
class ConsumedTokenResult:
    """Outcome of atomic single-use token consumption via PostgreSQL helper."""

    status: Literal[
        "consumed",
        "invalid_token",
        "token_used",
        "token_expired",
        "account_unavailable",
    ]
    user_id: uuid.UUID | None


def hash_verification_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest matching PostgreSQL helper regex `^[0-9a-f]{64}$`."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class VerificationTokenService:
    """Issues and atomically consumes hashed single-use email/reset tokens."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def issue_token(
        self,
        *,
        user_id: uuid.UUID,
        token_type: TokenType,
        ttl: timedelta,
    ) -> IssuedToken:
        """Invalidate older unused tokens of the same type and store a new hashed token."""
        raw_token = secrets.token_urlsafe(32)
        token_hash = hash_verification_token(raw_token)
        expires_at = datetime.now(UTC) + ttl

        stmt = text(
            """
            SELECT public.issue_user_verification_token(
                :p_user_id,
                :p_token_type,
                :p_token_hash,
                :p_expires_at
            )
            """
        )
        result = await self._db.execute(
            stmt,
            {
                "p_user_id": user_id,
                "p_token_type": token_type,
                "p_token_hash": token_hash,
                "p_expires_at": expires_at,
            },
        )
        token_id = result.scalar_one()
        return IssuedToken(token_id=token_id, raw_token=raw_token, expires_at=expires_at)

    async def consume_email_verification_token(self, raw_token: str) -> ConsumedTokenResult:
        """Atomically consume an email verification token and mark user verified."""
        return await self._consume_token(
            token_type="email_verification",
            raw_token=raw_token,
            new_password_hash=None,
        )

    async def consume_password_reset_token(
        self, *, raw_token: str, new_password_hash: str
    ) -> ConsumedTokenResult:
        """Atomically consume a password reset token, update hash, and revoke sessions."""
        return await self._consume_token(
            token_type="password_reset",
            raw_token=raw_token,
            new_password_hash=new_password_hash,
        )

    async def _consume_token(
        self,
        *,
        token_type: TokenType,
        raw_token: str,
        new_password_hash: str | None,
    ) -> ConsumedTokenResult:
        if not raw_token or len(raw_token) < 16:
            return ConsumedTokenResult(status="invalid_token", user_id=None)

        token_hash = hash_verification_token(raw_token)
        stmt = text(
            """
            SELECT out_status, out_user_id
            FROM public.consume_user_verification_token(
                :p_token_type,
                :p_token_hash,
                :p_new_password_hash
            )
            """
        )
        result = await self._db.execute(
            stmt,
            {
                "p_token_type": token_type,
                "p_token_hash": token_hash,
                "p_new_password_hash": new_password_hash,
            },
        )
        row = result.one()
        return ConsumedTokenResult(status=row.out_status, user_id=row.out_user_id)
