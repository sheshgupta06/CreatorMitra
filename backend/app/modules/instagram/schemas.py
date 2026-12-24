"""Response contracts for Instagram Unified Login connection endpoints."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class InstagramConnectStartResponse(BaseModel):
    """Authorization URL returned to the authenticated CreatorMitra frontend."""

    model_config = ConfigDict(frozen=True)

    authorization_url: str = Field(min_length=1, max_length=4096)


class InstagramAccountConnectionResponse(BaseModel):
    """Non-secret summary of a connected Instagram account."""

    model_config = ConfigDict(frozen=True)

    account_id: UUID
    instagram_user_id: str = Field(min_length=1, max_length=128)
    username: str = Field(min_length=1, max_length=128)
    connection_status: str = "connected"


class InstagramConfigStatusResponse(BaseModel):
    """Safe Meta OAuth configuration status without exposing credentials."""

    model_config = ConfigDict(frozen=True)

    flow: Literal["facebook_login_for_business_unified"] = (
        "facebook_login_for_business_unified"
    )
    app_id_configured: bool
    app_secret_configured: bool
    config_id_configured: bool
    redirect_uri_configured: bool
    token_vault_configured: bool
    oauth_ready: bool
    api_version: str
    callback_path: str = "/api/v1/auth/instagram/callback"


class InstagramTokenValidationResponse(BaseModel):
    """Token validation and expiry status for a connected Instagram account."""

    model_config = ConfigDict(frozen=True)

    instagram_user_id: str
    valid: bool
    connection_status: str
    expires_at: str | None = None
    message: str


class InstagramGraphSyncResponse(BaseModel):
    """Result of syncing permitted Instagram Graph API profile, media, and insights."""

    model_config = ConfigDict(frozen=True)

    instagram_user_id: str
    username: str
    creator_profile_id: UUID
    media_synced_count: int = Field(ge=0)
    account_insights_available: bool
    media_insights_synced_count: int = Field(ge=0)
    last_synced_at: str
    source_type: Literal["instagram_api"] = "instagram_api"
