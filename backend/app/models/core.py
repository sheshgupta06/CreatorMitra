"""Core foundation ORM models for auth/session persistence and initial ingestion tracking."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    and_,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, foreign, mapped_column, relationship

from app.database.base import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin, utc_now

if TYPE_CHECKING:
    from app.modules.analytics.models import PerformanceHistory
    from app.modules.audience.models import AudienceInsights
    from app.modules.creators.models import CreatorCategory, CreatorProfile
    from app.modules.media.models import CreatorMedia, MediaMetrics


class User(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """CreatorMitra platform user account supporting Email/Password and Google OIDC."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("auth_provider IN ('email', 'google')", name="valid_auth_provider"),
        CheckConstraint(
            "password_hash IS NOT NULL OR google_sub IS NOT NULL",
            name="ck_users_valid_credential_anchor",
        ),
        Index("uq_users_email_lower", text("lower(email)"), unique=True),
        Index(
            "uq_users_google_sub_non_null",
            "google_sub",
            unique=True,
            postgresql_where=text("google_sub IS NOT NULL"),
            sqlite_where=text("google_sub IS NOT NULL"),
        ),
    )

    email: Mapped[str] = mapped_column(String(320), nullable=False)
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    auth_provider: Mapped[str] = mapped_column(String(32), nullable=False, default="email")
    google_sub: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    roles: Mapped[list["UserRole"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    sessions: Mapped[list["UserSession"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    verification_tokens: Mapped[list["UserVerificationToken"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    social_accounts: Mapped[list["SocialAccount"]] = relationship(
        back_populates="owner",
        cascade="all, delete-orphan",
    )
    instagram_business_connections: Mapped[list["InstagramBusinessConnection"]] = relationship(
        back_populates="owner",
        cascade="all, delete-orphan",
    )
    import_jobs: Mapped[list["DataImportJob"]] = relationship(
        back_populates="owner",
        cascade="all, delete-orphan",
    )
    creator_profiles: Mapped[list["CreatorProfile"]] = relationship(
        back_populates="owner",
        cascade="all, delete-orphan",
    )
    creator_media: Mapped[list["CreatorMedia"]] = relationship(
        back_populates="owner",
        cascade="all, delete-orphan",
    )


class UserRole(Base, UUIDPrimaryKeyMixin):
    """Role assignment per user (`creator`, deferred `brand`, single `admin`)."""

    __tablename__ = "user_roles"
    __table_args__ = (
        UniqueConstraint("user_id", "role", name="uq_user_roles_user_id_role"),
        CheckConstraint("role IN ('creator', 'brand', 'admin')", name="valid_role"),
        Index(
            "uq_user_roles_single_admin",
            "role",
            unique=True,
            postgresql_where=text("role = 'admin'"),
            sqlite_where=text("role = 'admin'"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    user: Mapped["User"] = relationship(back_populates="roles")


class UserVerificationToken(Base, UUIDPrimaryKeyMixin):
    """Hashed single-use token store for email verification and password resets."""

    __tablename__ = "user_verification_tokens"
    __table_args__ = (
        CheckConstraint(
            "token_type IN ('email_verification', 'password_reset')",
            name="valid_token_type",
        ),
        Index("ix_user_verification_tokens_user_id", "user_id"),
        Index("ix_user_verification_tokens_expires_at", "expires_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    token_type: Mapped[str] = mapped_column(String(32), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    user: Mapped["User"] = relationship(back_populates="verification_tokens")


class UserSession(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Hashed refresh-token session entity supporting rotation and reuse detection."""

    __tablename__ = "user_sessions"
    __table_args__ = (
        Index("ix_user_sessions_user_id", "user_id"),
        Index("ix_user_sessions_token_family_id", "token_family_id"),
        Index("ix_user_sessions_expires_at", "expires_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    token_family_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        default=uuid.uuid4,
    )
    refresh_token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    replaced_by_session_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("user_sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)

    user: Mapped["User"] = relationship(back_populates="sessions")


class DataSource(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Registry of authorized/auditable data sources."""

    __tablename__ = "data_sources"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('meta_api', 'user_upload', 'synthetic_demo', "
            "'public_dataset', 'paid_provider')",
            name="valid_source_type",
        ),
        CheckConstraint(
            "audit_status IN ('pending', 'verified', 'rejected')",
            name="valid_audit_status",
        ),
    )

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    origin_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    license_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    audit_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    import_jobs: Mapped[list["DataImportJob"]] = relationship(back_populates="data_source")
    creator_profiles: Mapped[list["CreatorProfile"]] = relationship(back_populates="data_source")
    creator_categories: Mapped[list["CreatorCategory"]] = relationship(
        back_populates="data_source"
    )
    creator_media: Mapped[list["CreatorMedia"]] = relationship(back_populates="data_source")
    media_metrics: Mapped[list["MediaMetrics"]] = relationship(back_populates="data_source")
    performance_snapshots: Mapped[list["PerformanceHistory"]] = relationship(
        back_populates="data_source"
    )
    audience_insights: Mapped[list["AudienceInsights"]] = relationship(back_populates="data_source")


class DataImportJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """User-owned async ingestion job record."""

    __tablename__ = "data_import_jobs"
    __table_args__ = (
        CheckConstraint("file_format IN ('csv', 'json', 'api_sync')", name="valid_file_format"),
        CheckConstraint(
            "status IN ('queued', 'processing', 'completed', 'failed')",
            name="valid_status",
        ),
        CheckConstraint("rows_total >= 0", name="non_negative_rows_total"),
        CheckConstraint("rows_accepted >= 0", name="non_negative_rows_accepted"),
        CheckConstraint("rows_rejected >= 0", name="non_negative_rows_rejected"),
        Index("ix_data_import_jobs_owner_created", "owner_user_id", "created_at"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    data_source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="RESTRICT"),
        nullable=False,
    )
    file_format: Mapped[str] = mapped_column(String(16), nullable=False)
    s3_object_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued")
    rows_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_accepted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_rejected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_summary_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    owner: Mapped["User"] = relationship(back_populates="import_jobs")
    data_source: Mapped["DataSource"] = relationship(back_populates="import_jobs")
    creator_profiles: Mapped[list["CreatorProfile"]] = relationship(back_populates="import_job")
    creator_media: Mapped[list["CreatorMedia"]] = relationship(back_populates="import_job")


class InstagramBusinessConnection(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Encrypted Unified Login token shared by the owner's selected Instagram accounts."""

    __tablename__ = "instagram_business_connections"
    __table_args__ = (
        CheckConstraint(
            "connection_status IN ('connected', 'expired', 'revoked', 'disconnected')",
            name="valid_connection_status",
        ),
        UniqueConstraint(
            "owner_user_id",
            "client_business_id",
            name="uq_instagram_business_connections_owner_business",
        ),
        UniqueConstraint(
            "id",
            "owner_user_id",
            name="uq_instagram_business_connections_id_owner",
        ),
        Index(
            "ix_instagram_business_connections_owner_user_id",
            "owner_user_id",
        ),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    client_business_id: Mapped[str] = mapped_column(String(128), nullable=False)
    config_id: Mapped[str] = mapped_column(String(255), nullable=False)
    encrypted_access_token: Mapped[str] = mapped_column(Text, nullable=False)
    encryption_key_version: Mapped[str] = mapped_column(String(32), nullable=False)
    token_type: Mapped[str] = mapped_column(String(32), nullable=False, default="bearer")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    connection_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="connected"
    )
    last_connected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    owner: Mapped["User"] = relationship(back_populates="instagram_business_connections")
    social_accounts: Mapped[list["SocialAccount"]] = relationship(
        back_populates="instagram_business_connection",
        primaryjoin=lambda: and_(
            InstagramBusinessConnection.id == foreign(SocialAccount.business_connection_id),
            InstagramBusinessConnection.owner_user_id == SocialAccount.owner_user_id,
        ),
    )


class SocialAccount(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Verified Meta Instagram identity anchored to a single CreatorMitra user."""

    __tablename__ = "social_accounts"
    __table_args__ = (
        UniqueConstraint("platform", "ig_user_id", name="uq_social_accounts_platform_ig_user_id"),
        CheckConstraint("platform = 'instagram'", name="valid_platform"),
        CheckConstraint(
            "connection_status IN ('connected', 'expired', 'revoked', 'disconnected')",
            name="valid_connection_status",
        ),
        CheckConstraint(
            "account_type IS NULL OR account_type IN "
            "('creator', 'business', 'MEDIA_CREATOR', 'BUSINESS')",
            name="valid_account_type",
        ),
        ForeignKeyConstraint(
            ["business_connection_id", "owner_user_id"],
            [
                "instagram_business_connections.id",
                "instagram_business_connections.owner_user_id",
            ],
            name="fk_social_accounts_business_connection_owner",
            ondelete="CASCADE",
        ),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_connection_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    platform: Mapped[str] = mapped_column(String(32), nullable=False, default="instagram")
    ig_user_id: Mapped[str] = mapped_column(String(128), nullable=False)
    username: Mapped[str] = mapped_column(String(128), nullable=False)
    account_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    connection_status: Mapped[str] = mapped_column(String(32), nullable=False, default="connected")
    granted_scopes: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    owner: Mapped["User"] = relationship(back_populates="social_accounts")
    instagram_business_connection: Mapped["InstagramBusinessConnection | None"] = relationship(
        back_populates="social_accounts",
        primaryjoin=lambda: and_(
            InstagramBusinessConnection.id == foreign(SocialAccount.business_connection_id),
            InstagramBusinessConnection.owner_user_id == SocialAccount.owner_user_id,
        ),
    )
    oauth_token: Mapped["OAuthToken | None"] = relationship(
        back_populates="social_account",
        cascade="all, delete-orphan",
        uselist=False,
    )
    creator_profiles: Mapped[list["CreatorProfile"]] = relationship(
        back_populates="social_account"
    )
    audience_insights: Mapped[list["AudienceInsights"]] = relationship(
        back_populates="social_account"
    )


class OAuthToken(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Encrypted OAuth token vault (ciphertext only; never exposed to browser or logs)."""

    __tablename__ = "oauth_tokens"

    social_account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("social_accounts.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    encrypted_access_token: Mapped[str] = mapped_column(Text, nullable=False)
    encryption_key_version: Mapped[str] = mapped_column(String(32), nullable=False, default="v1")
    token_type: Mapped[str] = mapped_column(String(32), nullable=False, default="bearer")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    social_account: Mapped["SocialAccount"] = relationship(back_populates="oauth_token")


class DataDeletionRequest(Base, UUIDPrimaryKeyMixin):
    """Non-PII deletion receipt table backing Meta deletion status confirmation checks."""

    __tablename__ = "data_deletion_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'completed', 'already_deleted')",
            name="valid_status",
        ),
    )

    confirmation_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    ig_user_id_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )


# Register Milestone 3 domain models on Base.metadata whenever core models are imported.
from app.modules.analytics.models import PerformanceHistory  # noqa: E402, F401
from app.modules.audience.models import AudienceInsights  # noqa: E402, F401
from app.modules.creators.models import (  # noqa: E402, F401
    ContentCategory,
    CreatorCategory,
    CreatorProfile,
)
from app.modules.growth_strategy.models import (  # noqa: E402, F401
    ActionPlan,
    ActionPlanTask,
    GeneratedContentIdea,
    GrowthRecommendation,
    GrowthStrategy,
    GrowthStrategyVersion,
    RecommendationFeedback,
)
from app.modules.media.models import CreatorMedia, MediaMetrics  # noqa: E402, F401
from app.modules.reel_studio.models import (  # noqa: E402, F401
    ContentGenerationJob,
    CreatorBrandVoice,
    GeneratedContentAsset,
    ReelContentVersion,
    ReelProject,
)
