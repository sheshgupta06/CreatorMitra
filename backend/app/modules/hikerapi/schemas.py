"""Safe response contracts for HikerAPI integration."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import ProvenanceMetadata


class HikerAPIBalance(BaseModel):
    """Public balance metadata returned by HikerAPI."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    requests: int = Field(ge=0)
    rate: int = Field(ge=0)
    currency: str = Field(min_length=1, max_length=16)
    amount: float = Field(ge=0)


class HikerAPIPublicProfile(BaseModel):
    """Selected public Instagram profile fields; private/contact fields are excluded."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    pk: str
    username: str | None = None
    full_name: str | None = None
    is_private: bool | None = None
    profile_pic_url: str | None = None
    profile_pic_url_hd: str | None = None
    is_verified: bool | None = None
    media_count: int | None = Field(default=None, ge=0)
    follower_count: int | None = Field(default=None, ge=0)
    following_count: int | None = Field(default=None, ge=0)
    biography: str | None = None
    external_url: str | None = None
    account_type: int | None = None
    is_business: bool | None = None
    business_category_name: str | None = None
    category_name: str | None = None
    category: str | None = None

    @field_validator("pk", mode="before")
    @classmethod
    def normalize_pk(cls, value: object) -> str:
        """Normalize HikerAPI integer or string IDs to a stable string."""
        if value is None or isinstance(value, bool):
            raise ValueError("Profile ID must be a string or integer.")
        return str(value)


class HikerAPIStatusResponse(BaseModel):
    """Provider configuration and balance status."""

    model_config = ConfigDict(frozen=True)

    configured: bool
    available: bool
    balance: HikerAPIBalance | None = None


class HikerAPIPublicProfileResponse(BaseModel):
    """Explicit provider attribution for public profile data."""

    model_config = ConfigDict(frozen=True)

    provider: Literal["hikerapi"] = "hikerapi"
    profile: HikerAPIPublicProfile
    stored_profile_id: UUID
    provenance: ProvenanceMetadata


class HikerAPIConnectionResponse(BaseModel):
    """Owner-scoped public-profile connection and independent sync status."""

    model_config = ConfigDict(frozen=True)

    profile_id: UUID
    social_account_id: UUID
    username: str
    full_name: str | None
    profile_picture_url: str | None
    follower_count: int | None
    following_count: int | None
    media_count: int | None
    connection_status: Literal["connected", "disconnected"]
    sync_status: Literal["synced", "pending"]
    last_synced_at: datetime | None
    provenance: ProvenanceMetadata


class HikerAPIConnectionListResponse(BaseModel):
    """List of owner-scoped public-profile connections."""

    model_config = ConfigDict(frozen=True)

    items: list[HikerAPIConnectionResponse]


class HikerAPIDisconnectResponse(BaseModel):
    """Explicit disconnect acknowledgement with historical-data retention."""

    model_config = ConfigDict(frozen=True)

    disconnected: bool = True
    profile_id: UUID
    connection_status: Literal["disconnected"] = "disconnected"
    historical_data_preserved: bool = True


class HikerAPISyncContentResponse(BaseModel):
    """Result of an explicit public media/content sync for a saved profile."""

    model_config = ConfigDict(frozen=True)

    profile_id: UUID
    username: str
    synced_count: int = Field(ge=0)
    last_synced_at: datetime
    provenance: ProvenanceMetadata
