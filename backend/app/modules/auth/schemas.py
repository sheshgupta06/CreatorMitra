"""Strict Pydantic v2 DTOs for CreatorMitra platform authentication services and HTTP API."""

import re
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_and_validate_email(raw_email: str) -> str:
    """Normalize whitespace and casing and enforce basic email syntax."""
    cleaned = raw_email.strip().lower()
    if not cleaned or len(cleaned) > 320 or not _EMAIL_PATTERN.match(cleaned):
        raise ValueError("Enter a valid email address.")
    return cleaned


NormalizedEmail = Annotated[str, AfterValidator(normalize_and_validate_email)]


class StrictAuthModel(BaseModel):
    """Base schema rejecting unknown fields such as client-supplied role overrides."""

    model_config = ConfigDict(extra="forbid")


class SignupRequest(StrictAuthModel):
    """Email/password account registration payload (role is always server-assigned)."""

    email: NormalizedEmail
    password: str = Field(min_length=10, max_length=128)
    display_name: str | None = Field(default=None, max_length=255)


class LoginRequest(StrictAuthModel):
    """Email/password sign-in payload."""

    email: NormalizedEmail
    password: str = Field(min_length=1, max_length=128)


class VerifyEmailRequest(StrictAuthModel):
    """Single-use email verification token confirmation payload."""

    token: str = Field(min_length=16, max_length=512)


class ResendVerificationRequest(StrictAuthModel):
    """Anti-enumeration email verification resend request."""

    email: NormalizedEmail


class ForgotPasswordRequest(StrictAuthModel):
    """Anti-enumeration password reset request."""

    email: NormalizedEmail


class ResetPasswordRequest(StrictAuthModel):
    """Single-use password reset token confirmation payload."""

    token: str = Field(min_length=16, max_length=512)
    new_password: str = Field(min_length=10, max_length=128)


class GoogleLinkConfirmRequest(StrictAuthModel):
    """Explicit authenticated Google account linking payload requiring recent re-auth."""

    id_token: str = Field(min_length=32, max_length=8192)
    current_password: str = Field(min_length=1, max_length=128)


class AuthenticatedUserSummary(BaseModel):
    """Sanitized summary of an authenticated CreatorMitra platform user."""

    user_id: uuid.UUID
    email: str
    role: Literal["creator", "brand", "admin"]
    auth_provider: Literal["email", "google"]
    is_email_verified: bool
    display_name: str | None = None


class AuthLoginOutcome(BaseModel):
    """Authenticated platform login result carrying raw refresh token for cookie setting."""

    user_id: uuid.UUID
    email: str
    role: Literal["creator", "brand", "admin"]
    auth_provider: Literal["email", "google"] = "email"
    is_email_verified: bool = True
    display_name: str | None = None
    raw_refresh_token: str
    refresh_expires_at: datetime


class GoogleAuthOutcome(BaseModel):
    """Result of Google OIDC verification and collision-safe account provisioning."""

    status: Literal["authenticated", "provisioned", "link_required"]
    user_id: uuid.UUID | None = None
    role: Literal["creator", "brand", "admin"] | None = None
    email: str | None = None
    raw_refresh_token: str | None = None
    refresh_expires_at: datetime | None = None
    message: str


class TokenActionOutcome(BaseModel):
    """Standardized response for anti-enumeration and verification token operations."""

    status: Literal["accepted", "consumed"]
    user_id: uuid.UUID | None = None
    email_delivered_externally: bool = False
    delivery_status: Literal["external_dispatched", "in_memory_captured"] | None = None
    message: str


class SignupResponse(BaseModel):
    """Public signup response with honest email delivery status and zero secret leakage."""

    user_id: uuid.UUID
    email_verification_required: bool = True
    email_delivered_externally: bool
    delivery_status: Literal["external_dispatched", "in_memory_captured"] | None = None
    message: str


class LoginResponse(BaseModel):
    """Cookie-based login response exposing sanitized user profile only."""

    authenticated: bool = True
    user: AuthenticatedUserSummary


class RefreshResponse(BaseModel):
    """Cookie rotation acknowledgement response without raw token exposure."""

    refreshed: bool = True


class VerifyEmailResponse(BaseModel):
    """Email verification completion response."""

    verified: bool = True
    user_id: uuid.UUID
    message: str


class AntiEnumerationEmailResponse(BaseModel):
    """Constant-shape response for resend-verification and forgot-password."""

    accepted: bool = True
    email_delivered_externally: bool
    delivery_status: Literal["external_dispatched", "in_memory_captured"]
    message: str


class ResetPasswordResponse(BaseModel):
    """Password reset completion response."""

    password_reset: bool = True
    message: str


class GoogleLinkResponse(BaseModel):
    """Explicit Google account linking confirmation response."""

    linked: bool = True
    user_id: uuid.UUID
    message: str


class InstagramConnectionSummary(BaseModel):
    """Non-secret summary of a user's post-login Instagram account connection."""

    platform: Literal["instagram"]
    ig_user_id: str
    username: str | None = None
    account_type: str | None = None
    connection_status: str
    granted_scopes: list[str]
    last_synced_at: datetime | None = None


class AuthMeResponse(BaseModel):
    """Authenticated current user profile with optional separated Instagram connection summary."""

    user: AuthenticatedUserSummary
    instagram_connection: InstagramConnectionSummary | None = None
