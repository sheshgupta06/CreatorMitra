"""Core security primitives: token hashing, JWT parsing, CSRF validation, and owner isolation."""

import hashlib
import hmac
import re
import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

import jwt
from fastapi import Depends, Request, status
from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.database.session import get_db, set_tenant_context
from app.models.core import User, UserRole


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Server-verified authenticated identity extracted from signed session token."""

    user_id: uuid.UUID
    role: str


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a cryptographically secure URL-safe opaque token."""
    return secrets.token_urlsafe(nbytes)


def hash_refresh_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of a refresh token; never persist plaintext tokens."""
    if not raw_token or not raw_token.strip():
        raise ValueError("Refresh token must not be empty.")
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    user_id: uuid.UUID,
    role: str,
    settings: Settings | None = None,
) -> str:
    """Create a short-lived signed JWT access token."""
    cfg = settings or get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=cfg.access_token_ttl_minutes)).timestamp()),
    }
    return str(jwt.encode(payload, cfg.jwt_signing_key, algorithm=cfg.jwt_algorithm))


def decode_access_token(
    token: str,
    settings: Settings | None = None,
) -> AuthenticatedPrincipal:
    """Verify and decode a signed JWT access token."""
    cfg = settings or get_settings()
    try:
        payload = jwt.decode(
            token,
            cfg.jwt_signing_key,
            algorithms=[cfg.jwt_algorithm],
            options={"require": ["sub", "role", "exp", "type"]},
        )
        if payload.get("type") != "access":
            raise InvalidTokenError("Invalid token type.")
        user_id = uuid.UUID(str(payload["sub"]))
        role = str(payload["role"])
    except (InvalidTokenError, ValueError, KeyError) as exc:
        raise AppException(
            code="UNAUTHORIZED",
            message="Authentication credentials are missing or invalid.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc
    return AuthenticatedPrincipal(user_id=user_id, role=role)


def extract_bearer_or_cookie_token(
    request: Request,
    settings: Settings | None = None,
) -> str | None:
    """Extract access token from Authorization header or configured HttpOnly access cookie."""
    cfg = settings or get_settings()
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        if token:
            return token
    cookie_token = request.cookies.get(cfg.access_cookie_name)
    if cookie_token:
        return cookie_token.strip()
    return None


def get_current_principal(
    request: Request,
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> AuthenticatedPrincipal:
    """FastAPI dependency resolving verified user identity strictly server-side."""
    token = extract_bearer_or_cookie_token(request, settings=settings)
    if not token:
        raise AppException(
            code="UNAUTHORIZED",
            message="Authentication credentials are required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return decode_access_token(token, settings=settings)


async def verify_active_user_in_db(db: AsyncSession, user_id: uuid.UUID) -> tuple[User, str]:
    """Verify user exists, is active, is not deleted, and return authoritative DB role."""
    user = await db.get(User, user_id)
    if user is None or not user.is_active or user.deleted_at is not None:
        raise AppException(
            code="ACCOUNT_UNAVAILABLE",
            message="Account is disabled, deleted, or unavailable.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    role_rows = (
        await db.execute(select(UserRole.role).where(UserRole.user_id == user_id))
    ).scalars().all()
    if not role_rows:
        return user, "creator"
    resolved_role = "admin" if "admin" in role_rows else role_rows[0]
    return user, resolved_role


async def get_active_principal_and_db(
    request: Request,
    settings: Settings = Depends(get_settings),  # noqa: B008
    db: AsyncSession = Depends(get_db),  # noqa: B008
) -> tuple[AuthenticatedPrincipal, AsyncSession]:
    """Verify JWT, start RLS-scoped transaction, and check active/non-deleted user in DB."""
    principal = get_current_principal(request, settings=settings)
    if not db.in_transaction():
        await db.begin()
    await set_tenant_context(db, principal.user_id)
    _, db_role = await verify_active_user_in_db(db, principal.user_id)
    return AuthenticatedPrincipal(user_id=principal.user_id, role=db_role), db


def require_role(*allowed_roles: str) -> Callable[..., AuthenticatedPrincipal]:
    """Dependency factory enforcing active DB-verified principal status and RBAC roles."""
    allowed_set = frozenset(allowed_roles)

    def _dependency(
        auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
            get_active_principal_and_db
        ),  # noqa: B008
    ) -> AuthenticatedPrincipal:
        principal, _db = auth_ctx
        if principal.role not in allowed_set:
            raise AppException(
                code="FORBIDDEN",
                message="You do not have permission to perform this action.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return principal

    return _dependency


_TRYCLOUDFLARE_ORIGIN_RE = re.compile(r"^https://[a-z0-9-]+\.trycloudflare\.com$")


def _is_permitted_origin(origin_value: str, settings: Settings) -> bool:
    normalized = origin_value.rstrip("/")
    allowed = {o.rstrip("/") for o in settings.cors_origins_list}
    for candidate_url in (settings.frontend_base_url, settings.meta_redirect_uri):
        if candidate_url:
            parsed = urlparse(candidate_url)
            if parsed.scheme and parsed.netloc:
                allowed.add(f"{parsed.scheme}://{parsed.netloc}".rstrip("/"))
    if normalized in allowed:
        return True
    if settings.app_env == "development" and _TRYCLOUDFLARE_ORIGIN_RE.fullmatch(normalized):
        return True
    return False


def verify_allowed_origin(
    request: Request,
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> None:
    """Enforce fail-closed Origin/Referer allowlist on state-changing requests."""
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return

    origin = request.headers.get("Origin")
    referer = request.headers.get("Referer")

    if origin:
        if not _is_permitted_origin(origin, settings):
            raise AppException(
                code="CSRF_ORIGIN_MISMATCH",
                message="Request origin is not permitted.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
    elif referer:
        parsed = urlparse(referer)
        ref_origin = f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
        if not _is_permitted_origin(ref_origin, settings):
            raise AppException(
                code="CSRF_ORIGIN_MISMATCH",
                message="Request referer is not permitted.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
    else:
        raise AppException(
            code="CSRF_ORIGIN_MISMATCH",
            message="Missing Origin or Referer header on state-changing request.",
            status_code=status.HTTP_403_FORBIDDEN,
        )


def verify_csrf_request(
    request: Request,
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> None:
    """Enforce fail-closed Origin/Referer + double-submit CSRF validation on mutations."""
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return

    verify_allowed_origin(request, settings)

    cookie_csrf = request.cookies.get(settings.csrf_cookie_name)
    header_csrf = request.headers.get(settings.csrf_header_name)
    if (
        not cookie_csrf
        or not header_csrf
        or not hmac.compare_digest(cookie_csrf.encode("utf-8"), header_csrf.encode("utf-8"))
    ):
        raise AppException(
            code="CSRF_TOKEN_INVALID",
            message="Missing or invalid CSRF token.",
            status_code=status.HTTP_403_FORBIDDEN,
        )


def enforce_resource_owner(
    resource_owner_id: uuid.UUID,
    principal: AuthenticatedPrincipal,
) -> None:
    """Reject cross-user access unless principal owns the target resource."""
    if resource_owner_id != principal.user_id:
        raise AppException(
            code="FORBIDDEN",
            message="You do not have permission to access this resource.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
