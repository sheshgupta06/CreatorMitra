"""Instagram account connection endpoints, separate from CreatorMitra platform auth."""

from __future__ import annotations

import hashlib
import re
import time
import uuid
from collections.abc import Sequence
from urllib.parse import urlencode, urlsplit

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.auth import get_auth_rate_limiter, get_oauth_state_store
from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.core.security import (
    AuthenticatedPrincipal,
    generate_opaque_token,
    get_active_principal_and_db,
    verify_csrf_request,
)
from app.models.core import InstagramBusinessConnection, SocialAccount
from app.modules.auth.oauth_state import OAuthStateBundle, OAuthStateStore, sanitize_next_path
from app.modules.auth.rate_limiter import AuthRateLimiter
from app.modules.instagram.provider import InstagramUnifiedLoginClient
from app.modules.instagram.schemas import (
    InstagramAccountConnectionResponse,
    InstagramConfigStatusResponse,
    InstagramConnectStartResponse,
    InstagramGraphSyncResponse,
    InstagramTokenValidationResponse,
)
from app.modules.instagram.service import (
    disconnect_account,
    effective_account_connection_status,
    get_instagram_config_status,
    persist_connected_accounts,
    sync_connected_account_data,
    validate_account_token,
)

logger = get_logger(__name__)

router = APIRouter(prefix="/auth/instagram", tags=["instagram-account-connection"])
_STATE_TTL_SECONDS = 600
_STATE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{20,128}$")
_MAX_AUTHORIZATION_CODE_LENGTH = 2048
_ACCOUNT_RETURN_PATH = "/reel-studio"
_SAFE_CALLBACK_ERROR_CODES = frozenset(
    {
        "invalid_state",
        "authorization_denied",
        "authorization_failed",
        "missing_code",
        "invalid_code",
        "permission_required",
        "authorization_expired",
        "no_accounts_available",
        "account_conflict",
        "token_exchange_failed",
        "account_discovery_failed",
        "connection_save_failed",
        "connection_failed",
    }
)


def get_instagram_oauth_client(
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> InstagramUnifiedLoginClient:
    """Provide the Facebook Login for Business Unified Login API client."""
    return InstagramUnifiedLoginClient(settings)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client and request.client.host else "unknown"


def _audit_user_hash(user_id: uuid.UUID) -> str:
    return hashlib.sha256(user_id.bytes).hexdigest()[:16]


def _callback_values(request: Request, key: str) -> list[str]:
    return request.query_params.getlist(key)


@router.get(
    "/status",
    response_model=InstagramConfigStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Check non-secret Meta OAuth and TokenVault configuration readiness",
)
async def instagram_oauth_status(
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> InstagramConfigStatusResponse:
    """Return boolean configuration readiness without exposing credentials."""
    _principal, _db = auth_ctx
    return get_instagram_config_status(settings)


@router.post(
    "/connect",
    response_model=InstagramConnectStartResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_csrf_request)],
    summary="Start an authenticated Instagram account connection",
)
async def start_instagram_connection(
    response: Response,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    state_store: OAuthStateStore = Depends(get_oauth_state_store),  # noqa: B008
    rate_limiter: AuthRateLimiter = Depends(get_auth_rate_limiter),  # noqa: B008
    oauth_client: InstagramUnifiedLoginClient = Depends(get_instagram_oauth_client),  # noqa: B008
) -> InstagramConnectStartResponse:
    """Generate an authorization URL with a single-use state bound to the active user."""
    principal, _db = auth_ctx
    await rate_limiter.enforce("instagram_oauth_start", str(principal.user_id))

    state = generate_opaque_token()
    authorization_url = oauth_client.build_authorization_url(state)
    state_bundle = OAuthStateBundle(
        mode="account_link",
        code_verifier=None,
        nonce=None,
        next_path=sanitize_next_path(_ACCOUNT_RETURN_PATH),
        expires_at_ts=time.time() + _STATE_TTL_SECONDS,
        owner_user_id=str(principal.user_id),
    )
    await state_store.save_state(
        state,
        state_bundle,
        ttl_seconds=_STATE_TTL_SECONDS,
        namespace="instagram",
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    logger.info(
        "instagram_oauth_started",
        owner_id_hash=_audit_user_hash(principal.user_id),
    )
    return InstagramConnectStartResponse(authorization_url=authorization_url)


@router.get(
    "/callback",
    status_code=status.HTTP_303_SEE_OTHER,
    summary="Complete Instagram Unified Login account connection",
)
async def instagram_oauth_callback(
    request: Request,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    state_store: OAuthStateStore = Depends(get_oauth_state_store),  # noqa: B008
    rate_limiter: AuthRateLimiter = Depends(get_auth_rate_limiter),  # noqa: B008
    oauth_client: InstagramUnifiedLoginClient = Depends(get_instagram_oauth_client),  # noqa: B008
) -> RedirectResponse:
    """Validate the authenticated user's single-use state, exchange the code, and link accounts."""
    principal, db = auth_ctx
    await rate_limiter.enforce("instagram_oauth_callback", _client_ip(request))

    state_values = _callback_values(request, "state")
    if len(state_values) != 1 or not _STATE_PATTERN.fullmatch(state_values[0]):
        logger.warning(
            "instagram_oauth_callback_rejected",
            reason="invalid_state",
            owner_id_hash=_audit_user_hash(principal.user_id),
        )
        return _callback_failure_redirect(
            settings,
            _ACCOUNT_RETURN_PATH,
            "invalid_state",
            owner_user_id=principal.user_id,
        )

    bundle = await state_store.pop_state(state_values[0], namespace="instagram")
    if (
        bundle is None
        or bundle.mode != "account_link"
        or bundle.owner_user_id != str(principal.user_id)
    ):
        logger.warning(
            "instagram_oauth_callback_rejected",
            reason="state_missing_or_owner_mismatch",
            owner_id_hash=_audit_user_hash(principal.user_id),
        )
        return _callback_failure_redirect(
            settings,
            _ACCOUNT_RETURN_PATH,
            "invalid_state",
            owner_user_id=principal.user_id,
        )

    provider_errors = _callback_values(request, "error")
    if provider_errors:
        was_denied = "access_denied" in provider_errors
        error_code = "authorization_denied" if was_denied else "authorization_failed"
        return _callback_failure_redirect(
            settings,
            bundle.next_path,
            error_code,
            owner_user_id=principal.user_id,
            denied=was_denied,
        )

    code_values = _callback_values(request, "code")
    if len(code_values) == 0 or (len(code_values) == 1 and not code_values[0]):
        return _callback_failure_redirect(
            settings,
            bundle.next_path,
            "missing_code",
            owner_user_id=principal.user_id,
        )
    if (
        len(code_values) != 1
        or len(code_values[0]) > _MAX_AUTHORIZATION_CODE_LENGTH
        or any(ord(char) < 0x21 or ord(char) == 0x7F for char in code_values[0])
    ):
        return _callback_failure_redirect(
            settings,
            bundle.next_path,
            "invalid_code",
            owner_user_id=principal.user_id,
        )

    try:
        token = await oauth_client.exchange_code(code_values[0])
    except AppException as exc:
        error_code = _safe_callback_error_code(exc.code, "token_exchange_failed")
        return _callback_failure_redirect(
            settings,
            bundle.next_path,
            error_code,
            owner_user_id=principal.user_id,
        )

    try:
        client_business_id, accounts = await oauth_client.discover_accounts(token.access_token)
    except AppException as exc:
        error_code = _safe_callback_error_code(exc.code, "account_discovery_failed")
        return _callback_failure_redirect(
            settings,
            bundle.next_path,
            error_code,
            owner_user_id=principal.user_id,
        )

    try:
        account_count = await persist_connected_accounts(
            db,
            settings=settings,
            owner_user_id=principal.user_id,
            config_id=(settings.meta_login_config_id or "").strip(),
            client_business_id=client_business_id,
            token=token,
            accounts=accounts,
        )
    except AppException as exc:
        error_code = _safe_callback_error_code(exc.code, "connection_save_failed")
        return _callback_failure_redirect(
            settings,
            bundle.next_path,
            error_code,
            owner_user_id=principal.user_id,
        )

    response = _callback_redirect_response(
        settings,
        bundle.next_path,
        result="connected",
    )
    logger.info(
        "instagram_oauth_callback_succeeded",
        owner_id_hash=_audit_user_hash(principal.user_id),
        account_count=account_count,
    )
    return response


@router.get(
    "/accounts",
    response_model=list[InstagramAccountConnectionResponse],
    summary="List Instagram accounts linked to the active CreatorMitra user",
)
async def list_instagram_accounts(
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> Sequence[InstagramAccountConnectionResponse]:
    """Return only the current tenant's Instagram account summaries."""
    principal, db = auth_ctx
    account_rows = (
        await db.execute(
            select(
                SocialAccount,
                InstagramBusinessConnection.connection_status,
                InstagramBusinessConnection.expires_at,
            )
            .outerjoin(
                InstagramBusinessConnection,
                and_(
                    SocialAccount.business_connection_id == InstagramBusinessConnection.id,
                    SocialAccount.owner_user_id == InstagramBusinessConnection.owner_user_id,
                ),
            )
            .where(SocialAccount.owner_user_id == principal.user_id)
            .order_by(SocialAccount.created_at, SocialAccount.id)
        )
    ).all()
    return [
        InstagramAccountConnectionResponse(
            account_id=account.id,
            instagram_user_id=account.ig_user_id,
            username=account.username,
            connection_status=effective_account_connection_status(
                account.connection_status,
                business_connection_status,
                expires_at,
            ),
        )
        for account, business_connection_status, expires_at in account_rows
    ]


@router.delete(
    "/accounts/{instagram_user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf_request)],
    summary="Disconnect one Instagram account from the active user",
)
async def disconnect_instagram_account(
    instagram_user_id: str,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
) -> Response:
    """Remove local token material and unlink the account without cross-tenant disclosure."""
    principal, db = auth_ctx
    if not instagram_user_id.strip() or len(instagram_user_id) > 128:
        raise AppException(
            code="INSTAGRAM_ACCOUNT_NOT_FOUND",
            message="Instagram account is not connected.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    await disconnect_account(
        db,
        owner_user_id=principal.user_id,
        instagram_user_id=instagram_user_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/accounts/{instagram_user_id}/validate",
    response_model=InstagramTokenValidationResponse,
    summary="Validate stored Meta token and expiry for a connected Instagram account",
)
async def validate_instagram_account_token(
    instagram_user_id: str,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    oauth_client: InstagramUnifiedLoginClient = Depends(get_instagram_oauth_client),  # noqa: B008
) -> InstagramTokenValidationResponse:
    """Verify stored token decryption, expiry, and Graph API validity."""
    principal, db = auth_ctx
    return await validate_account_token(
        db,
        settings=settings,
        owner_user_id=principal.user_id,
        instagram_user_id=instagram_user_id,
        oauth_client=oauth_client,
    )


@router.post(
    "/accounts/{instagram_user_id}/sync",
    response_model=InstagramGraphSyncResponse,
    dependencies=[Depends(verify_csrf_request)],
    summary="Sync authorized Instagram Graph API profile, media, and permitted insights",
)
async def sync_instagram_account_graph_data(
    instagram_user_id: str,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    oauth_client: InstagramUnifiedLoginClient = Depends(get_instagram_oauth_client),  # noqa: B008
) -> InstagramGraphSyncResponse:
    """Fetch and persist Graph API profile, media, and insights for an owned account."""
    principal, db = auth_ctx
    return await sync_connected_account_data(
        db,
        settings=settings,
        owner_user_id=principal.user_id,
        instagram_user_id=instagram_user_id,
        oauth_client=oauth_client,
    )


def _callback_redirect_response(
    settings: Settings,
    next_path: str,
    *,
    result: str,
    error_code: str | None = None,
) -> RedirectResponse:
    params = {"instagram": result}
    if error_code is not None:
        params["instagram_error"] = (
            error_code if error_code in _SAFE_CALLBACK_ERROR_CODES else "connection_failed"
        )
    target = _callback_redirect_target(settings, next_path, params)
    response = RedirectResponse(target, status_code=status.HTTP_303_SEE_OTHER)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


def _callback_failure_redirect(
    settings: Settings,
    next_path: str,
    error_code: str,
    *,
    owner_user_id: uuid.UUID,
    denied: bool = False,
) -> RedirectResponse:
    safe_code = (
        error_code if error_code in _SAFE_CALLBACK_ERROR_CODES else "connection_failed"
    )
    logger.warning(
        "instagram_oauth_callback_failed",
        failure_code=safe_code,
        owner_id_hash=_audit_user_hash(owner_user_id),
    )
    return _callback_redirect_response(
        settings,
        next_path,
        result="denied" if denied else "error",
        error_code=safe_code,
    )


def _safe_callback_error_code(provider_code: str, fallback: str) -> str:
    return {
        "META_PERMISSION_REQUIRED": "permission_required",
        "META_TOKEN_EXPIRED": "authorization_expired",
        "INSTAGRAM_ACCOUNT_NOT_FOUND": "no_accounts_available",
        "INSTAGRAM_ACCOUNT_CONFLICT": "account_conflict",
    }.get(provider_code, fallback)


def _callback_redirect_target(
    settings: Settings,
    next_path: str,
    params: dict[str, str],
) -> str:
    base_url = settings.frontend_base_url.rstrip("/")
    parsed = urlsplit(base_url)
    if (
        not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or (
            settings.app_env in {"staging", "production"}
            and parsed.scheme.lower() != "https"
        )
    ):
        raise AppException(
            code="INSTAGRAM_OAUTH_UNAVAILABLE",
            message="Instagram account connection is not configured.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    return (
        f"{base_url}{sanitize_next_path(next_path)}"
        f"?{urlencode(params)}"
    )
