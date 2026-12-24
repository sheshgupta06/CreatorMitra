"""Session persistence, refresh token rotation, reuse detection, and revocation service."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import status
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.core.security import generate_opaque_token, hash_refresh_token
from app.models.core import User, UserSession


@dataclass(frozen=True)
class IssuedSession:
    """Returned to auth callers upon issuance/rotation; raw token is never persisted."""

    session_id: uuid.UUID
    token_family_id: uuid.UUID
    raw_refresh_token: str
    expires_at: datetime


class SessionService:
    """Manages hashed refresh token sessions in PostgreSQL."""

    def __init__(self, db: AsyncSession, refresh_ttl_days: int = 14) -> None:
        self.db = db
        self.refresh_ttl_days = refresh_ttl_days

    async def create_session(self, user_id: uuid.UUID) -> IssuedSession:
        """Issue a new root refresh-token session after verifying active, non-deleted user."""
        user = await self.db.get(User, user_id)
        if user is None or not user.is_active or user.deleted_at is not None:
            raise AppException(
                code="ACCOUNT_UNAVAILABLE",
                message="Cannot create session for disabled or deleted user.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        raw_token = generate_opaque_token()
        expires_at = datetime.now(UTC) + timedelta(days=self.refresh_ttl_days)
        session = UserSession(
            user_id=user_id,
            token_family_id=uuid.uuid4(),
            refresh_token_hash=hash_refresh_token(raw_token),
            expires_at=expires_at,
        )
        self.db.add(session)
        await self.db.flush()
        return IssuedSession(
            session_id=session.id,
            token_family_id=session.token_family_id,
            raw_refresh_token=raw_token,
            expires_at=expires_at,
        )

    async def rotate_session(self, raw_refresh_token: str) -> tuple[uuid.UUID, IssuedSession]:
        """Rotate an active refresh token, or revoke its entire family on token reuse."""
        token_hash = hash_refresh_token(raw_refresh_token)
        result = await self.db.execute(
            select(UserSession).where(UserSession.refresh_token_hash == token_hash)
        )
        current = result.scalar_one_or_none()
        if current is None:
            raise AppException(
                code="INVALID_SESSION",
                message="Refresh session is invalid.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        now = datetime.now(UTC)

        # Reuse detection: if a previously rotated/revoked token is re-presented,
        # invalidate every active session sharing this token_family_id.
        if current.revoked_at is not None:
            await self.db.execute(
                update(UserSession)
                .where(
                    UserSession.token_family_id == current.token_family_id,
                    UserSession.revoked_at.is_(None),
                )
                .values(revoked_at=now, revoked_reason="reuse_detected")
            )
            await self.db.flush()
            raise AppException(
                code="SESSION_REUSE_DETECTED",
                message="Refresh token reuse detected; session family revoked.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        if current.expires_at <= now:
            current.revoked_at = now
            current.revoked_reason = "expired"
            await self.db.flush()
            raise AppException(
                code="SESSION_EXPIRED",
                message="Refresh session has expired.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        user = await self.db.get(User, current.user_id)
        if user is None or not user.is_active or user.deleted_at is not None:
            await self.db.execute(
                update(UserSession)
                .where(
                    UserSession.token_family_id == current.token_family_id,
                    UserSession.revoked_at.is_(None),
                )
                .values(revoked_at=now, revoked_reason="account_unavailable")
            )
            await self.db.flush()
            raise AppException(
                code="ACCOUNT_UNAVAILABLE",
                message="Account is disabled, deleted, or unavailable.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        new_raw = generate_opaque_token()
        new_expires_at = now + timedelta(days=self.refresh_ttl_days)
        replacement = UserSession(
            user_id=current.user_id,
            token_family_id=current.token_family_id,
            refresh_token_hash=hash_refresh_token(new_raw),
            expires_at=new_expires_at,
        )
        self.db.add(replacement)
        await self.db.flush()

        current.revoked_at = now
        current.revoked_reason = "rotated"
        current.replaced_by_session_id = replacement.id
        await self.db.flush()

        return current.user_id, IssuedSession(
            session_id=replacement.id,
            token_family_id=replacement.token_family_id,
            raw_refresh_token=new_raw,
            expires_at=new_expires_at,
        )

    async def revoke_session(self, raw_refresh_token: str, reason: str = "logout") -> bool:
        """Revoke an active session matching the given refresh token."""
        token_hash = hash_refresh_token(raw_refresh_token)
        result = await self.db.execute(
            select(UserSession).where(UserSession.refresh_token_hash == token_hash)
        )
        session = result.scalar_one_or_none()
        if session is None or session.revoked_at is not None:
            return False

        session.revoked_at = datetime.now(UTC)
        session.revoked_reason = reason
        await self.db.flush()
        return True

    async def revoke_all_user_sessions(
        self,
        user_id: uuid.UUID,
        reason: str = "logout_all",
    ) -> int:
        """Revoke all active sessions belonging to `user_id`."""
        now = datetime.now(UTC)
        res = await self.db.execute(
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=now, revoked_reason=reason)
        )
        await self.db.flush()
        return int(getattr(res, "rowcount", 0) or 0)

    async def rotate_session_preauth(
        self,
        raw_refresh_token: str,
    ) -> tuple[uuid.UUID, str, IssuedSession]:
        """Rotate refresh session via hardened SECURITY DEFINER DB function under NOBYPASSRLS."""
        token_hash = hash_refresh_token(raw_refresh_token)
        new_raw = generate_opaque_token()
        new_hash = hash_refresh_token(new_raw)
        new_expires_at = datetime.now(UTC) + timedelta(days=self.refresh_ttl_days)

        row = (
            await self.db.execute(
                text(
                    "SELECT out_status, out_user_id, out_role, out_session_id, "
                    "out_token_family_id, out_expires_at "
                    "FROM public.rotate_refresh_session_by_hash(:tok, :new_tok, :exp)"
                ),
                {"tok": token_hash, "new_tok": new_hash, "exp": new_expires_at},
            )
        ).one()

        status_code_map = {
            "invalid_session": ("INVALID_SESSION", "Refresh session is invalid."),
            "reuse_detected": (
                "SESSION_REUSE_DETECTED",
                "Refresh token reuse detected; session family revoked.",
            ),
            "session_expired": ("SESSION_EXPIRED", "Refresh session has expired."),
            "account_unavailable": (
                "ACCOUNT_UNAVAILABLE",
                "Account is disabled, deleted, or unavailable.",
            ),
        }
        out_status = str(row[0])
        if out_status != "rotated":
            code, msg = status_code_map.get(
                out_status, ("INVALID_SESSION", "Refresh session is invalid.")
            )
            raise AppException(
                code=code,
                message=msg,
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        return (
            row[1],
            str(row[2]),
            IssuedSession(
                session_id=row[3],
                token_family_id=row[4],
                raw_refresh_token=new_raw,
                expires_at=row[5],
            ),
        )
