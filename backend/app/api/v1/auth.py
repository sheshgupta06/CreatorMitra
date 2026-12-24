"""Platform authentication HTTP endpoints (Blueprint Option 1)."""

from __future__ import annotations

import hmac
import time
import uuid
from collections.abc import AsyncGenerator
from functools import lru_cache
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.core.redis_client import build_settings_redis_client
from app.core.security import (
    AuthenticatedPrincipal,
    create_access_token,
    generate_opaque_token,
    get_active_principal_and_db,
    verify_allowed_origin,
    verify_csrf_request,
)
from app.database.session import get_db
from app.modules.auth.email_service import EmailSender, build_email_sender
from app.modules.auth.google_oauth import GoogleOIDCClient, generate_pkce_challenge
from app.modules.auth.oauth_state import (
    InMemoryOAuthStateStore,
    OAuthStateBundle,
    OAuthStateStore,
    RedisOAuthStateStore,
    sanitize_next_path,
)
from app.modules.auth.password_service import PasswordService
from app.modules.auth.platform_auth_service import PlatformAuthService
from app.modules.auth.rate_limiter import AuthRateLimiter, RedisRateLimitStore
from app.modules.auth.schemas import (
    AntiEnumerationEmailResponse,
    AuthenticatedUserSummary,
    AuthMeResponse,
    ForgotPasswordRequest,
    GoogleLinkConfirmRequest,
    GoogleLinkResponse,
    LoginRequest,
    LoginResponse,
    RefreshResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    ResetPasswordResponse,
    SignupRequest,
    SignupResponse,
    VerifyEmailRequest,
    VerifyEmailResponse,
)
from app.modules.auth.session_service import SessionService
from app.modules.auth.verification_service import VerificationTokenService

logger = get_logger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

GOOGLE_STATE_COOKIE_NAME = "cm_google_oauth_state"
_OAUTH_STATE_TTL_SECONDS = 600


@lru_cache
def get_password_service() -> PasswordService:
    """Return cached Argon2id password service (computes dummy hash once)."""
    return PasswordService()


def get_email_sender(
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> EmailSender:
    """Return configured email sender or fail-closed stub."""
    return build_email_sender(settings)


async def get_auth_rate_limiter(
    request: Request,
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> AsyncGenerator[AuthRateLimiter, None]:
    """Provide Redis-backed sliding-window rate limiter reusing shared lifespan pool."""
    shared = getattr(request.app.state, "redis_client", None)
    if shared is not None:
        yield AuthRateLimiter(RedisRateLimitStore(shared))
        return

    client = build_settings_redis_client(settings)
    try:
        yield AuthRateLimiter(RedisRateLimitStore(client))
    finally:
        await client.aclose()


async def get_oauth_state_store(
    request: Request,
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> AsyncGenerator[OAuthStateStore, None]:
    """Provide Redis single-use OAuth state store reusing shared lifespan pool."""
    shared = getattr(request.app.state, "redis_client", None)
    if shared is not None:
        yield RedisOAuthStateStore(shared)
        return

    client = build_settings_redis_client(settings)
    try:
        yield RedisOAuthStateStore(client)
    finally:
        await client.aclose()


def get_google_oidc_client(
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> GoogleOIDCClient:
    """Provide Google OIDC + PKCE client."""
    return GoogleOIDCClient(settings)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client and request.client.host else "unknown"


def _build_platform_auth_service(
    *,
    db: AsyncSession,
    settings: Settings,
    password_service: PasswordService,
    email_sender: EmailSender,
    google_client: GoogleOIDCClient,
) -> PlatformAuthService:
    return PlatformAuthService(
        db=db,
        settings=settings,
        password_service=password_service,
        token_service=VerificationTokenService(db),
        email_sender=email_sender,
        session_service=SessionService(db, refresh_ttl_days=settings.refresh_token_ttl_days),
        google_client=google_client,
    )


def _set_auth_cookies(
    response: Response,
    *,
    settings: Settings,
    user_id: uuid.UUID,
    role: str,
    raw_refresh_token: str,
) -> None:
    access_jwt = create_access_token(user_id=user_id, role=role, settings=settings)
    csrf_token = generate_opaque_token(24)

    response.set_cookie(
        key=settings.access_cookie_name,
        value=access_jwt,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
        max_age=settings.access_token_ttl_minutes * 60,
        domain=settings.cookie_domain,
    )
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=raw_refresh_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path=f"{settings.api_v1_prefix}/auth",
        max_age=settings.refresh_token_ttl_days * 86400,
        domain=settings.cookie_domain,
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
        max_age=settings.refresh_token_ttl_days * 86400,
        domain=settings.cookie_domain,
    )


def _clear_auth_cookies(response: Response, *, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.access_cookie_name,
        path="/",
        domain=settings.cookie_domain,
    )
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=f"{settings.api_v1_prefix}/auth",
        domain=settings.cookie_domain,
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        path="/",
        domain=settings.cookie_domain,
    )


def _clear_google_state_cookie(response: Response, *, settings: Settings) -> None:
    response.delete_cookie(
        key=GOOGLE_STATE_COOKIE_NAME,
        path=f"{settings.api_v1_prefix}/auth/google",
        domain=settings.cookie_domain,
    )


@router.post(
    "/signup",
    response_model=SignupResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_allowed_origin)],
    summary="Register a CreatorMitra account with email and password",
)
async def signup(
    request: Request,
    payload: SignupRequest,
    db: AsyncSession = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    password_service: PasswordService = Depends(get_password_service),  # noqa: B008
    email_sender: EmailSender = Depends(get_email_sender),  # noqa: B008
    rate_limiter: AuthRateLimiter = Depends(get_auth_rate_limiter),  # noqa: B008
    google_client: GoogleOIDCClient = Depends(get_google_oidc_client),  # noqa: B008
) -> SignupResponse:
    await rate_limiter.enforce("signup", f"{_client_ip(request)}:{payload.email}")
    service = _build_platform_auth_service(
        db=db,
        settings=settings,
        password_service=password_service,
        email_sender=email_sender,
        google_client=google_client,
    )
    if not db.in_transaction():
        await db.begin()
    outcome = await service.signup_email(payload)
    await db.commit()
    assert outcome.user_id is not None
    if settings.email_verification_required:
        assert outcome.delivery_status is not None
    else:
        assert outcome.delivery_status is None
    return SignupResponse(
        user_id=outcome.user_id,
        email_verification_required=settings.email_verification_required,
        email_delivered_externally=outcome.email_delivered_externally,
        delivery_status=outcome.delivery_status,
        message=outcome.message,
    )


@router.post(
    "/login",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_allowed_origin)],
    summary="Authenticate with email and password and issue HttpOnly session cookies",
)
async def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    password_service: PasswordService = Depends(get_password_service),  # noqa: B008
    email_sender: EmailSender = Depends(get_email_sender),  # noqa: B008
    rate_limiter: AuthRateLimiter = Depends(get_auth_rate_limiter),  # noqa: B008
    google_client: GoogleOIDCClient = Depends(get_google_oidc_client),  # noqa: B008
) -> LoginResponse:
    await rate_limiter.enforce("login", f"{_client_ip(request)}:{payload.email}")
    await rate_limiter.enforce("login_account", payload.email)
    service = _build_platform_auth_service(
        db=db,
        settings=settings,
        password_service=password_service,
        email_sender=email_sender,
        google_client=google_client,
    )
    if not db.in_transaction():
        await db.begin()
    outcome = await service.login_email(payload)
    await db.commit()

    _set_auth_cookies(
        response,
        settings=settings,
        user_id=outcome.user_id,
        role=outcome.role,
        raw_refresh_token=outcome.raw_refresh_token,
    )
    return LoginResponse(
        authenticated=True,
        user=AuthenticatedUserSummary(
            user_id=outcome.user_id,
            email=outcome.email,
            role=outcome.role,
            auth_provider=outcome.auth_provider,
            is_email_verified=outcome.is_email_verified,
            display_name=outcome.display_name,
        ),
    )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf_request)],
    summary="Revoke current refresh session and clear platform session cookies",
)
async def logout(
    request: Request,
    response: Response,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> Response:
    _principal, db = auth_ctx
    raw_refresh = request.cookies.get(settings.refresh_cookie_name)
    if raw_refresh and raw_refresh.strip():
        await SessionService(db, refresh_ttl_days=settings.refresh_token_ttl_days).revoke_session(
            raw_refresh.strip(), reason="logout"
        )
    await db.commit()
    response.status_code = status.HTTP_204_NO_CONTENT
    _clear_auth_cookies(response, settings=settings)
    return response


@router.post(
    "/logout-all",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf_request)],
    summary="Revoke all active platform sessions for the authenticated user",
)
async def logout_all(
    response: Response,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> Response:
    principal, db = auth_ctx
    await SessionService(
        db, refresh_ttl_days=settings.refresh_token_ttl_days
    ).revoke_all_user_sessions(principal.user_id, reason="logout_all")
    await db.commit()
    response.status_code = status.HTTP_204_NO_CONTENT
    _clear_auth_cookies(response, settings=settings)
    return response


@router.post(
    "/refresh",
    response_model=RefreshResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_csrf_request)],
    summary="Rotate HttpOnly refresh session cookie and issue fresh access JWT cookie",
)
async def refresh_session(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    rate_limiter: AuthRateLimiter = Depends(get_auth_rate_limiter),  # noqa: B008
) -> RefreshResponse:
    await rate_limiter.enforce("refresh", _client_ip(request))
    raw_refresh = request.cookies.get(settings.refresh_cookie_name)
    if not raw_refresh or not raw_refresh.strip():
        raise AppException(
            code="INVALID_SESSION",
            message="Refresh session cookie is missing.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if not db.in_transaction():
        await db.begin()
    session_service = SessionService(db, refresh_ttl_days=settings.refresh_token_ttl_days)
    try:
        user_id, role, rotated = await session_service.rotate_session_preauth(raw_refresh.strip())
    except AppException:
        # Persist security revocations (reuse_detected / expired / account_unavailable).
        await db.commit()
        raise

    await db.commit()
    _set_auth_cookies(
        response,
        settings=settings,
        user_id=user_id,
        role=role,
        raw_refresh_token=rotated.raw_refresh_token,
    )
    return RefreshResponse(refreshed=True)


@router.get(
    "/me",
    response_model=AuthMeResponse,
    status_code=status.HTTP_200_OK,
    summary="Return active CreatorMitra user profile and separated Instagram summary",
)
async def get_me(
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    password_service: PasswordService = Depends(get_password_service),  # noqa: B008
    email_sender: EmailSender = Depends(get_email_sender),  # noqa: B008
    google_client: GoogleOIDCClient = Depends(get_google_oidc_client),  # noqa: B008
) -> AuthMeResponse:
    principal, db = auth_ctx
    service = _build_platform_auth_service(
        db=db,
        settings=settings,
        password_service=password_service,
        email_sender=email_sender,
        google_client=google_client,
    )
    role = cast(Literal["creator", "brand", "admin"], principal.role)
    user_summary, ig_summary = await service.get_current_user_profile(
        authenticated_user_id=principal.user_id,
        resolved_role=role,
    )
    return AuthMeResponse(user=user_summary, instagram_connection=ig_summary)


@router.post(
    "/verify-email",
    response_model=VerifyEmailResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_allowed_origin)],
    summary="Consume single-use email verification token",
)
async def verify_email(
    request: Request,
    payload: VerifyEmailRequest,
    db: AsyncSession = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    password_service: PasswordService = Depends(get_password_service),  # noqa: B008
    email_sender: EmailSender = Depends(get_email_sender),  # noqa: B008
    rate_limiter: AuthRateLimiter = Depends(get_auth_rate_limiter),  # noqa: B008
    google_client: GoogleOIDCClient = Depends(get_google_oidc_client),  # noqa: B008
) -> VerifyEmailResponse:
    await rate_limiter.enforce("resend_verification", _client_ip(request))
    service = _build_platform_auth_service(
        db=db,
        settings=settings,
        password_service=password_service,
        email_sender=email_sender,
        google_client=google_client,
    )
    if not db.in_transaction():
        await db.begin()
    outcome = await service.verify_email(payload)
    await db.commit()
    assert outcome.user_id is not None
    return VerifyEmailResponse(verified=True, user_id=outcome.user_id, message=outcome.message)


@router.post(
    "/resend-verification",
    response_model=AntiEnumerationEmailResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_allowed_origin)],
    summary="Request verification email resend without exposing account existence",
)
async def resend_verification(
    request: Request,
    payload: ResendVerificationRequest,
    db: AsyncSession = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    password_service: PasswordService = Depends(get_password_service),  # noqa: B008
    email_sender: EmailSender = Depends(get_email_sender),  # noqa: B008
    rate_limiter: AuthRateLimiter = Depends(get_auth_rate_limiter),  # noqa: B008
    google_client: GoogleOIDCClient = Depends(get_google_oidc_client),  # noqa: B008
) -> AntiEnumerationEmailResponse:
    await rate_limiter.enforce("resend_verification", f"{_client_ip(request)}:{payload.email}")
    await rate_limiter.enforce("resend_verification_ip", _client_ip(request))
    service = _build_platform_auth_service(
        db=db,
        settings=settings,
        password_service=password_service,
        email_sender=email_sender,
        google_client=google_client,
    )
    if not db.in_transaction():
        await db.begin()
    outcome = await service.resend_verification(payload)
    await db.commit()
    assert outcome.delivery_status is not None
    return AntiEnumerationEmailResponse(
        accepted=True,
        email_delivered_externally=outcome.email_delivered_externally,
        delivery_status=outcome.delivery_status,
        message=outcome.message,
    )


@router.post(
    "/forgot-password",
    response_model=AntiEnumerationEmailResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_allowed_origin)],
    summary="Request password reset without exposing email registration status",
)
async def forgot_password(
    request: Request,
    payload: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    password_service: PasswordService = Depends(get_password_service),  # noqa: B008
    email_sender: EmailSender = Depends(get_email_sender),  # noqa: B008
    rate_limiter: AuthRateLimiter = Depends(get_auth_rate_limiter),  # noqa: B008
    google_client: GoogleOIDCClient = Depends(get_google_oidc_client),  # noqa: B008
) -> AntiEnumerationEmailResponse:
    await rate_limiter.enforce("forgot_password", f"{_client_ip(request)}:{payload.email}")
    await rate_limiter.enforce("forgot_password_ip", _client_ip(request))
    service = _build_platform_auth_service(
        db=db,
        settings=settings,
        password_service=password_service,
        email_sender=email_sender,
        google_client=google_client,
    )
    if not db.in_transaction():
        await db.begin()
    outcome = await service.forgot_password(payload)
    await db.commit()
    assert outcome.delivery_status is not None
    return AntiEnumerationEmailResponse(
        accepted=True,
        email_delivered_externally=outcome.email_delivered_externally,
        delivery_status=outcome.delivery_status,
        message=outcome.message,
    )


@router.post(
    "/reset-password",
    response_model=ResetPasswordResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_allowed_origin)],
    summary="Reset password using single-use token and revoke all active sessions",
)
async def reset_password(
    request: Request,
    response: Response,
    payload: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    password_service: PasswordService = Depends(get_password_service),  # noqa: B008
    email_sender: EmailSender = Depends(get_email_sender),  # noqa: B008
    rate_limiter: AuthRateLimiter = Depends(get_auth_rate_limiter),  # noqa: B008
    google_client: GoogleOIDCClient = Depends(get_google_oidc_client),  # noqa: B008
) -> ResetPasswordResponse:
    await rate_limiter.enforce("reset_password", _client_ip(request))
    service = _build_platform_auth_service(
        db=db,
        settings=settings,
        password_service=password_service,
        email_sender=email_sender,
        google_client=google_client,
    )
    if not db.in_transaction():
        await db.begin()
    outcome = await service.reset_password(payload)
    await db.commit()
    _clear_auth_cookies(response, settings=settings)
    return ResetPasswordResponse(password_reset=True, message=outcome.message)


@router.get(
    "/google/start",
    status_code=status.HTTP_302_FOUND,
    summary="Initiate Google OIDC with PKCE authorization redirect",
)
async def google_start(
    request: Request,
    next: Annotated[str | None, Query(max_length=256)] = None,
    settings: Settings = Depends(get_settings),  # noqa: B008
    rate_limiter: AuthRateLimiter = Depends(get_auth_rate_limiter),  # noqa: B008
    state_store: OAuthStateStore = Depends(get_oauth_state_store),  # noqa: B008
    google_client: GoogleOIDCClient = Depends(get_google_oidc_client),  # noqa: B008
) -> RedirectResponse:
    await rate_limiter.enforce("google_callback", _client_ip(request))
    challenge = generate_pkce_challenge()
    auth_url = google_client.build_authorization_url(challenge)
    bundle = OAuthStateBundle(
        mode="login",
        code_verifier=challenge.code_verifier,
        nonce=challenge.nonce,
        next_path=sanitize_next_path(next),
        expires_at_ts=time.time() + _OAUTH_STATE_TTL_SECONDS,
    )
    await state_store.save_state(
        challenge.state, bundle, ttl_seconds=_OAUTH_STATE_TTL_SECONDS
    )

    redirect = RedirectResponse(url=auth_url, status_code=status.HTTP_302_FOUND)
    redirect.set_cookie(
        key=GOOGLE_STATE_COOKIE_NAME,
        value=challenge.state,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path=f"{settings.api_v1_prefix}/auth/google",
        max_age=_OAUTH_STATE_TTL_SECONDS,
        domain=settings.cookie_domain,
    )
    return redirect


@router.get(
    "/google/callback",
    status_code=status.HTTP_302_FOUND,
    summary="Handle Google OIDC PKCE callback with state validation and collision safety",
)
async def google_callback(
    request: Request,
    state: Annotated[str | None, Query(max_length=512)] = None,
    code: Annotated[str | None, Query(max_length=2048)] = None,
    error: Annotated[str | None, Query(max_length=256)] = None,
    db: AsyncSession = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    password_service: PasswordService = Depends(get_password_service),  # noqa: B008
    email_sender: EmailSender = Depends(get_email_sender),  # noqa: B008
    rate_limiter: AuthRateLimiter = Depends(get_auth_rate_limiter),  # noqa: B008
    state_store: OAuthStateStore = Depends(get_oauth_state_store),  # noqa: B008
    google_client: GoogleOIDCClient = Depends(get_google_oidc_client),  # noqa: B008
) -> RedirectResponse:
    await rate_limiter.enforce("google_callback", _client_ip(request))

    cookie_state = request.cookies.get(GOOGLE_STATE_COOKIE_NAME)
    if (
        not state
        or not cookie_state
        or not hmac.compare_digest(cookie_state.encode("utf-8"), state.encode("utf-8"))
    ):
        raise AppException(
            code="OAUTH_STATE_INVALID",
            message="OAuth authentication state is missing or invalid.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    bundle = await state_store.pop_state(state)
    if (
        bundle is None
        or bundle.mode != "login"
        or not bundle.code_verifier
        or not bundle.nonce
    ):
        raise AppException(
            code="OAUTH_STATE_INVALID",
            message="OAuth authentication state has expired or already been used.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if error or not code or not code.strip():
        raise AppException(
            code="GOOGLE_AUTH_FAILED",
            message="Google authentication was cancelled or failed.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    service = _build_platform_auth_service(
        db=db,
        settings=settings,
        password_service=password_service,
        email_sender=email_sender,
        google_client=google_client,
    )
    frontend_base = settings.frontend_base_url.rstrip("/")

    if not db.in_transaction():
        await db.begin()
    try:
        outcome = await service.authenticate_google(
            code=code.strip(),
            code_verifier=bundle.code_verifier,
            expected_nonce=bundle.nonce,
        )
    except AppException as exc:
        await db.rollback()
        if exc.code == "ACCOUNT_LINKING_UNAVAILABLE":
            redirect = RedirectResponse(
                url=f"{frontend_base}/login?error=email_verification_required",
                status_code=status.HTTP_302_FOUND,
            )
            _clear_google_state_cookie(redirect, settings=settings)
            return redirect
        raise

    if outcome.status == "link_required":
        await db.rollback()
        redirect = RedirectResponse(
            url=f"{frontend_base}/login?error=link_required",
            status_code=status.HTTP_302_FOUND,
        )
        _clear_google_state_cookie(redirect, settings=settings)
        return redirect

    await db.commit()
    assert outcome.user_id is not None and outcome.role is not None
    assert outcome.raw_refresh_token is not None
    redirect = RedirectResponse(
        url=f"{frontend_base}{bundle.next_path}",
        status_code=status.HTTP_302_FOUND,
    )
    _clear_google_state_cookie(redirect, settings=settings)
    _set_auth_cookies(
        redirect,
        settings=settings,
        user_id=outcome.user_id,
        role=outcome.role,
        raw_refresh_token=outcome.raw_refresh_token,
    )
    return redirect


@router.post(
    "/link/google",
    response_model=GoogleLinkResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_csrf_request)],
    summary="Explicitly link verified Google identity after password reauthentication",
)
async def link_google_account(
    payload: GoogleLinkConfirmRequest,
    auth_ctx: tuple[AuthenticatedPrincipal, AsyncSession] = Depends(
        get_active_principal_and_db
    ),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    password_service: PasswordService = Depends(get_password_service),  # noqa: B008
    email_sender: EmailSender = Depends(get_email_sender),  # noqa: B008
    rate_limiter: AuthRateLimiter = Depends(get_auth_rate_limiter),  # noqa: B008
    google_client: GoogleOIDCClient = Depends(get_google_oidc_client),  # noqa: B008
) -> GoogleLinkResponse:
    principal, db = auth_ctx
    await rate_limiter.enforce("google_link", str(principal.user_id))
    service = _build_platform_auth_service(
        db=db,
        settings=settings,
        password_service=password_service,
        email_sender=email_sender,
        google_client=google_client,
    )
    outcome = await service.link_google_account(
        authenticated_user_id=principal.user_id,
        payload=payload,
    )
    await db.commit()
    assert outcome.user_id is not None
    return GoogleLinkResponse(
        linked=True,
        user_id=outcome.user_id,
        message=outcome.message,
    )


__all__ = [
    "InMemoryOAuthStateStore",
    "get_auth_rate_limiter",
    "get_email_sender",
    "get_google_oidc_client",
    "get_oauth_state_store",
    "get_password_service",
    "router",
]
