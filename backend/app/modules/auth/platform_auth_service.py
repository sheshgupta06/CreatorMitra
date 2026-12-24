"""CreatorMitra Option 1 platform authentication service (email/password + Google OIDC)."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any, Literal, cast

from fastapi import status
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.database.session import set_tenant_context
from app.models.core import SocialAccount, User
from app.modules.auth.email_service import EmailSender
from app.modules.auth.google_oauth import GoogleOIDCClient
from app.modules.auth.password_service import PasswordService
from app.modules.auth.schemas import (
    AuthenticatedUserSummary,
    AuthLoginOutcome,
    ForgotPasswordRequest,
    GoogleAuthOutcome,
    GoogleLinkConfirmRequest,
    InstagramConnectionSummary,
    LoginRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    SignupRequest,
    TokenActionOutcome,
    VerifyEmailRequest,
)
from app.modules.auth.session_service import SessionService
from app.modules.auth.verification_service import VerificationTokenService

logger = get_logger(__name__)

_GENERIC_VERIFICATION_RESEND_MSG = (
    "If that email address exists and requires verification, a verification link has been sent."
)
_GENERIC_FORGOT_PASSWORD_MSG = (
    "If that email address is registered, a password reset link has been sent."
)


class PlatformAuthService:
    """Orchestrates Blueprint Option 1 platform authentication and account recovery."""

    def __init__(
        self,
        *,
        db: AsyncSession,
        settings: Settings,
        password_service: PasswordService,
        token_service: VerificationTokenService,
        email_sender: EmailSender,
        session_service: SessionService,
        google_client: GoogleOIDCClient,
    ) -> None:
        self._db = db
        self._settings = settings
        self._passwords = password_service
        self._tokens = token_service
        self._email = email_sender
        self._sessions = session_service
        self._google = google_client

    async def signup_email(self, payload: SignupRequest) -> TokenActionOutcome:
        """Create a creator account and require email delivery outside local development."""
        if self._settings.email_verification_required:
            self._email.ensure_available()
        self._passwords.validate_password_policy(payload.password, email=payload.email)
        password_hash = self._passwords.hash_password(payload.password)

        try:
            async with self._db.begin_nested():
                result = await self._db.execute(
                    text(
                        """
                        SELECT out_user_id, out_email, out_role
                        FROM public.register_email_user(
                            :p_email,
                            :p_password_hash,
                            :p_display_name
                        )
                        """
                    ),
                    {
                        "p_email": payload.email,
                        "p_password_hash": password_hash,
                        "p_display_name": payload.display_name,
                    },
                )
                row = result.one()
        except IntegrityError as exc:
            logger.info("signup_duplicate_email_suppressed")
            raise AppException(
                code="SIGNUP_UNAVAILABLE",
                message="Unable to complete registration with the provided details.",
                status_code=status.HTTP_409_CONFLICT,
            ) from exc

        if not self._settings.email_verification_required:
            issued = await self._tokens.issue_token(
                user_id=row.out_user_id,
                token_type="email_verification",
                ttl=timedelta(hours=self._settings.email_verification_ttl_hours),
            )
            consumed = await self._tokens.consume_email_verification_token(issued.raw_token)
            if consumed.status != "consumed" or consumed.user_id != row.out_user_id:
                raise AppException(
                    code="SIGNUP_VERIFICATION_FAILED",
                    message="Unable to complete local account setup.",
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )
            return TokenActionOutcome(
                status="accepted",
                user_id=row.out_user_id,
                email_delivered_externally=False,
                delivery_status=None,
                message=(
                    "Account created. Email verification is disabled for local development; "
                    "you can sign in."
                ),
            )

        issued = await self._tokens.issue_token(
            user_id=row.out_user_id,
            token_type="email_verification",
            ttl=timedelta(hours=self._settings.email_verification_ttl_hours),
        )
        await self._email.send_verification_email(
            recipient=row.out_email,
            raw_token=issued.raw_token,
            expires_hours=self._settings.email_verification_ttl_hours,
        )
        return TokenActionOutcome(
            status="accepted",
            user_id=row.out_user_id,
            email_delivered_externally=self._email.is_external_delivery,
            delivery_status=self._email.delivery_status,
            message=(
                "Account created. Verification required before signing in."
                if not self._email.is_external_delivery
                else "Account created. Check your email to verify your account before signing in."
            ),
        )

    async def _lookup_platform_user(self, email: str) -> Any:
        lookup = await self._db.execute(
            text(
                """
                SELECT
                    out_user_id,
                    out_email,
                    out_password_hash,
                    out_auth_provider,
                    out_is_email_verified,
                    out_is_active,
                    out_role
                FROM public.get_platform_user_for_login(:p_email)
                """
            ),
            {"p_email": email},
        )
        return lookup.one_or_none()

    async def login_email(self, payload: LoginRequest) -> AuthLoginOutcome:
        """Verify Argon2id credentials before verification/active gates and create session."""
        row = await self._lookup_platform_user(payload.email)

        if row is None:
            self._passwords.verify_dummy(payload.password)
            raise AppException(
                code="INVALID_CREDENTIALS",
                message="Invalid email or password.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        # Always verify Argon2id hash before inspecting account verification/active state
        # so unverified/disabled-account enumeration via timing or error codes is impossible.
        password_ok = self._passwords.verify_password(payload.password, row.out_password_hash)
        if not password_ok or not bool(row.out_is_active):
            raise AppException(
                code="INVALID_CREDENTIALS",
                message="Invalid email or password.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        if not bool(row.out_is_email_verified):
            raise AppException(
                code="EMAIL_VERIFICATION_REQUIRED",
                message="Verify your email address before signing in.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        await set_tenant_context(self._db, row.out_user_id)
        issued_session = await self._sessions.create_session(user_id=row.out_user_id)
        user_obj = await self._db.get(User, row.out_user_id)
        role = cast(Literal["creator", "brand", "admin"], row.out_role)
        provider = cast(Literal["email", "google"], row.out_auth_provider)
        return AuthLoginOutcome(
            user_id=row.out_user_id,
            email=row.out_email,
            role=role,
            auth_provider=provider,
            is_email_verified=bool(row.out_is_email_verified),
            display_name=user_obj.display_name if user_obj else None,
            raw_refresh_token=issued_session.raw_refresh_token,
            refresh_expires_at=issued_session.expires_at,
        )

    async def verify_email(self, payload: VerifyEmailRequest) -> TokenActionOutcome:
        """Consume single-use verification token atomically."""
        outcome = await self._tokens.consume_email_verification_token(payload.token)
        if outcome.status != "consumed":
            raise AppException(
                code="INVALID_OR_EXPIRED_TOKEN",
                message="The verification link is invalid or has expired.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return TokenActionOutcome(
            status="consumed",
            user_id=outcome.user_id,
            message="Email verified successfully. You may now sign in.",
        )

    async def resend_verification(self, payload: ResendVerificationRequest) -> TokenActionOutcome:
        """Anti-enumeration email verification resend for unverified active email users."""
        self._email.ensure_available()
        row = await self._lookup_platform_user(payload.email)
        if (
            row is not None
            and bool(row.out_is_active)
            and not bool(row.out_is_email_verified)
            and row.out_auth_provider == "email"
        ):
            issued = await self._tokens.issue_token(
                user_id=row.out_user_id,
                token_type="email_verification",
                ttl=timedelta(hours=self._settings.email_verification_ttl_hours),
            )
            await self._email.send_verification_email(
                recipient=row.out_email,
                raw_token=issued.raw_token,
                expires_hours=self._settings.email_verification_ttl_hours,
            )

        return TokenActionOutcome(
            status="accepted",
            email_delivered_externally=self._email.is_external_delivery,
            delivery_status=self._email.delivery_status,
            message=_GENERIC_VERIFICATION_RESEND_MSG,
        )

    async def forgot_password(self, payload: ForgotPasswordRequest) -> TokenActionOutcome:
        """Anti-enumeration password reset request for active accounts with password anchors."""
        self._email.ensure_available()
        row = await self._lookup_platform_user(payload.email)
        if row is not None and bool(row.out_is_active) and row.out_password_hash is not None:
            issued = await self._tokens.issue_token(
                user_id=row.out_user_id,
                token_type="password_reset",
                ttl=timedelta(minutes=self._settings.password_reset_ttl_minutes),
            )
            await self._email.send_password_reset_email(
                recipient=row.out_email,
                raw_token=issued.raw_token,
                expires_minutes=self._settings.password_reset_ttl_minutes,
            )

        return TokenActionOutcome(
            status="accepted",
            email_delivered_externally=self._email.is_external_delivery,
            delivery_status=self._email.delivery_status,
            message=_GENERIC_FORGOT_PASSWORD_MSG,
        )

    async def reset_password(self, payload: ResetPasswordRequest) -> TokenActionOutcome:
        """Consume single-use reset token, update Argon2id hash, and revoke active sessions."""
        self._passwords.validate_password_policy(payload.new_password)
        new_hash = self._passwords.hash_password(payload.new_password)

        outcome = await self._tokens.consume_password_reset_token(
            raw_token=payload.token,
            new_password_hash=new_hash,
        )
        if outcome.status != "consumed":
            raise AppException(
                code="INVALID_OR_EXPIRED_TOKEN",
                message="The password reset link is invalid or has expired.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if outcome.user_id is not None:
            await self._send_security_alert_best_effort(
                user_id=outcome.user_id,
                event_name="Password changed",
                summary=(
                    "Your CreatorMitra password was changed using a password reset link, "
                    "and all active sessions were signed out."
                ),
            )

        return TokenActionOutcome(
            status="consumed",
            user_id=outcome.user_id,
            message="Password updated successfully. Sign in with your new password.",
        )

    async def _send_security_alert_best_effort(
        self, *, user_id: uuid.UUID, event_name: str, summary: str
    ) -> None:
        """Dispatch account security alert without failing already-committed mutations."""
        try:
            self._email.ensure_available()
        except AppException:
            return
        await set_tenant_context(self._db, user_id)
        user_obj = await self._db.get(User, user_id)
        if user_obj is None or not user_obj.email:
            return
        try:
            await self._email.send_security_notification(
                recipient=user_obj.email,
                event_name=event_name,
                summary=summary,
            )
        except AppException as exc:
            logger.warning(
                "security_notification_dispatch_failed",
                event_name=event_name,
                error_code=exc.code,
            )

    async def authenticate_google(
        self,
        *,
        code: str,
        code_verifier: str,
        expected_nonce: str,
    ) -> GoogleAuthOutcome:
        """Verify Google OIDC PKCE callback and handle SEC-02 collision safety."""
        id_token = await self._google.exchange_code(code=code, code_verifier=code_verifier)
        claims = await self._google.verify_id_token(
            id_token=id_token,
            expected_nonce=expected_nonce,
            require_nonce=True,
        )

        res = await self._db.execute(
            text(
                """
                SELECT out_status, out_user_id, out_role
                FROM public.authenticate_or_provision_google_user(
                    :p_google_sub,
                    :p_email,
                    :p_email_verified,
                    :p_display_name
                )
                """
            ),
            {
                "p_google_sub": claims.sub,
                "p_email": claims.email,
                "p_email_verified": claims.email_verified,
                "p_display_name": claims.display_name,
            },
        )
        row = res.one()

        if row.out_status == "unverified_email_collision":
            raise AppException(
                code="ACCOUNT_LINKING_UNAVAILABLE",
                message=(
                    "Complete email verification on your existing account before linking Google."
                ),
                status_code=status.HTTP_409_CONFLICT,
            )

        if row.out_status == "link_required":
            return GoogleAuthOutcome(
                status="link_required",
                email=claims.email,
                message=(
                    "An account with this verified email already exists. "
                    "Sign in with your password and explicitly link Google in account settings."
                ),
            )

        if row.out_status == "account_unavailable" or row.out_user_id is None:
            raise AppException(
                code="INVALID_CREDENTIALS",
                message="Unable to sign in with this account.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        await set_tenant_context(self._db, row.out_user_id)
        issued_session = await self._sessions.create_session(user_id=row.out_user_id)
        role = cast(Literal["creator", "brand", "admin"], row.out_role)
        outcome_status = cast(Literal["authenticated", "provisioned"], row.out_status)
        return GoogleAuthOutcome(
            status=outcome_status,
            user_id=row.out_user_id,
            role=role,
            email=claims.email,
            raw_refresh_token=issued_session.raw_refresh_token,
            refresh_expires_at=issued_session.expires_at,
            message="Signed in with Google.",
        )

    async def link_google_account(
        self,
        *,
        authenticated_user_id: uuid.UUID,
        payload: GoogleLinkConfirmRequest,
        expected_nonce: str | None = None,
        require_nonce: bool = False,
    ) -> TokenActionOutcome:
        """Explicitly link verified Google identity after recent password re-authentication."""
        await set_tenant_context(self._db, authenticated_user_id)
        user_row = (
            await self._db.execute(
                text(
                    """
                    SELECT id, email, password_hash, is_email_verified, is_active, deleted_at
                    FROM public.users
                    WHERE id = :uid
                    LIMIT 1
                    """
                ),
                {"uid": authenticated_user_id},
            )
        ).one_or_none()

        if (
            user_row is None
            or not bool(user_row.is_active)
            or user_row.deleted_at is not None
            or not bool(user_row.is_email_verified)
        ):
            raise AppException(
                code="ACCOUNT_UNAVAILABLE",
                message="Account is not eligible for Google linking.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        if not self._passwords.verify_password(payload.current_password, user_row.password_hash):
            raise AppException(
                code="INVALID_CREDENTIALS",
                message="Current password verification failed.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        claims = await self._google.verify_id_token(
            id_token=payload.id_token,
            expected_nonce=expected_nonce,
            require_nonce=require_nonce,
        )
        if claims.email != user_row.email.strip().lower():
            raise AppException(
                code="GOOGLE_LINK_EMAIL_MISMATCH",
                message="Google account email must match your verified CreatorMitra email.",
                status_code=status.HTTP_409_CONFLICT,
            )

        try:
            async with self._db.begin_nested():
                await self._db.execute(
                    text(
                        """
                        SELECT public.link_google_account_to_user(
                            :p_user_id,
                            :p_google_sub,
                            :p_google_email,
                            :p_email_verified
                        )
                        """
                    ),
                    {
                        "p_user_id": authenticated_user_id,
                        "p_google_sub": claims.sub,
                        "p_google_email": claims.email,
                        "p_email_verified": claims.email_verified,
                    },
                )
        except IntegrityError as exc:
            raise AppException(
                code="GOOGLE_LINK_CONFLICT",
                message="This Google identity cannot be linked to the account.",
                status_code=status.HTTP_409_CONFLICT,
            ) from exc
        except Exception as exc:
            msg = str(exc)
            if "GOOGLE_ALREADY_LINKED" in msg or "EMAIL_MISMATCH" in msg:
                raise AppException(
                    code="GOOGLE_LINK_CONFLICT",
                    message="This Google identity cannot be linked to the account.",
                    status_code=status.HTTP_409_CONFLICT,
                ) from exc
            raise

        await self._send_security_alert_best_effort(
            user_id=authenticated_user_id,
            event_name="Google sign-in linked",
            summary="A Google account was linked to your CreatorMitra profile.",
        )

        return TokenActionOutcome(
            status="consumed",
            user_id=authenticated_user_id,
            message="Google account linked successfully.",
        )

    async def get_current_user_profile(
        self,
        *,
        authenticated_user_id: uuid.UUID,
        resolved_role: Literal["creator", "brand", "admin"],
    ) -> tuple[AuthenticatedUserSummary, InstagramConnectionSummary | None]:
        """Return sanitized user profile and separated Instagram metadata under tenant RLS."""
        await set_tenant_context(self._db, authenticated_user_id)
        user_obj = await self._db.get(User, authenticated_user_id)
        if user_obj is None or not user_obj.is_active or user_obj.deleted_at is not None:
            raise AppException(
                code="ACCOUNT_UNAVAILABLE",
                message="Account is disabled, deleted, or unavailable.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        sa_row = (
            await self._db.execute(
                select(SocialAccount)
                .where(
                    SocialAccount.owner_user_id == authenticated_user_id,
                    SocialAccount.platform == "instagram",
                )
                .limit(1)
            )
        ).scalar_one_or_none()

        provider = cast(Literal["email", "google"], user_obj.auth_provider)
        user_summary = AuthenticatedUserSummary(
            user_id=user_obj.id,
            email=user_obj.email,
            role=resolved_role,
            auth_provider=provider,
            is_email_verified=bool(user_obj.is_email_verified),
            display_name=user_obj.display_name,
        )
        ig_summary = (
            InstagramConnectionSummary(
                platform="instagram",
                ig_user_id=sa_row.ig_user_id,
                username=sa_row.username,
                account_type=sa_row.account_type,
                connection_status=sa_row.connection_status,
                granted_scopes=list(sa_row.granted_scopes or []),
                last_synced_at=sa_row.last_synced_at,
            )
            if sa_row is not None
            else None
        )
        return user_summary, ig_summary
