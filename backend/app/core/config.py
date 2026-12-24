"""Centralized environment-backed Pydantic settings with strict security validation."""

import re
import secrets
from functools import lru_cache
from typing import Literal, NamedTuple
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from cryptography.fernet import Fernet
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_PLACEHOLDER_MARKERS = (
    "change-me",
    "changeme",
    "placeholder",
    "creatormitra-dev-secret",
    "secret-key",
    "replace-with",
)

LIBPQ_ONLY_QUERY_PARAMS = frozenset(
    {"sslmode", "sslrootcert", "sslcert", "sslkey", "target_session_attrs"}
)
SSL_REQUIRED_MODES = frozenset({"require", "verify-ca", "verify-full"})
LOCAL_DEV_DB_HOSTS = frozenset({"localhost", "127.0.0.1", "0.0.0.0", "postgres", "::1"})
DEV_DB_CREDENTIAL_MARKERS = (
    ":creatormitra@",
    "change_me",
    "change-me",
    "<db_password>",
    "[your-password]",
)


class ParsedDatabaseUrl(NamedTuple):
    """Normalized database DSN metadata compatible with asyncpg and SQLAlchemy."""

    url: str
    scheme: str
    host: str | None
    port: int | None
    ssl_mode: str | None


def normalize_asyncpg_scheme(scheme: str) -> str:
    """Normalize PostgreSQL URL schemes to SQLAlchemy's asyncpg dialect."""
    lowered = scheme.strip().lower()
    if lowered in {"postgres", "postgresql"}:
        return "postgresql+asyncpg"
    return lowered


def parse_database_url(raw_url: str) -> ParsedDatabaseUrl:
    """Parse a database URL, normalize scheme for asyncpg, and strip libpq-only query params."""
    cleaned = raw_url.strip()
    if not cleaned:
        raise ValueError("Database URL must not be empty.")

    parts = urlsplit(cleaned)
    scheme = normalize_asyncpg_scheme(parts.scheme)
    if not scheme:
        raise ValueError("Database URL must specify a valid scheme.")

    ssl_mode: str | None = None
    filtered_query: list[tuple[str, str]] = []
    if parts.query:
        for key, value in parse_qsl(parts.query, keep_blank_values=True):
            lowered_key = key.lower()
            if lowered_key == "sslmode":
                ssl_mode = value.strip().lower() or None
            if lowered_key in LIBPQ_ONLY_QUERY_PARAMS:
                continue
            filtered_query.append((key, value))

    normalized_url = urlunsplit(
        (scheme, parts.netloc, parts.path, urlencode(filtered_query), parts.fragment)
    )
    host = parts.hostname.lower() if parts.hostname else None
    try:
        port = parts.port
    except ValueError as exc:
        raise ValueError("Database URL contains an invalid port.") from exc

    return ParsedDatabaseUrl(
        url=normalized_url,
        scheme=scheme,
        host=host,
        port=port,
        ssl_mode=ssl_mode,
    )


def validate_fernet_key_format(raw_key: str, field_name: str) -> str:
    """Validate a 32-byte URL-safe base64 Fernet encryption key."""
    cleaned = raw_key.strip()
    try:
        Fernet(cleaned.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise ValueError(
            f"{field_name} must be a valid 32-byte URL-safe base64 Fernet key."
        ) from exc
    return cleaned


def ensure_non_placeholder_secret(
    value: str | None,
    field_name: str,
    min_length: int = 1,
) -> str:
    """Require a non-empty, non-placeholder secret meeting minimum length."""
    cleaned = (value or "").strip()
    lowered = cleaned.lower()
    if len(cleaned) < min_length or any(
        marker in lowered for marker in INSECURE_PLACEHOLDER_MARKERS
    ):
        if min_length > 1:
            raise ValueError(
                f"{field_name} must be an explicit secret of at least {min_length} characters "
                "in staging/production."
            )
        raise ValueError(
            f"{field_name} must be configured without placeholder values in staging/production."
        )
    return cleaned


class Settings(BaseSettings):
    """Application settings loaded from environment variables or local .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "CreatorMitra API"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_debug: bool = False
    api_v1_prefix: str = "/api/v1"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # CORS configuration (explicit allowlists only; no wildcards with credentials)
    cors_origins: str = "http://localhost:3000"
    cors_allowed_methods: str = "GET,POST,PUT,PATCH,DELETE,OPTIONS"
    cors_allowed_headers: str = "Authorization,Content-Type,X-CSRF-Token,X-Request-ID"

    # Database (Session Pooler for FastAPI runtime; Direct Connection or Session Pooler for Alembic)
    database_url: str = Field(
        default="postgresql+asyncpg://creatormitra:creatormitra@localhost:5432/creatormitra",
        description="SQLAlchemy async database URL (Session Pooler or local Postgres).",
    )
    direct_database_url: str | None = Field(
        default=None,
        description="Direct PostgreSQL URL preferred by Alembic migrations (never port 6543).",
    )
    database_ssl_mode: Literal["disable", "require"] = "disable"
    database_pool_size: int = Field(default=5, ge=1, le=50)
    database_max_overflow: int = Field(default=10, ge=0, le=100)
    database_pool_recycle: int = Field(default=1800, ge=60, le=7200)
    database_use_transaction_pooler: bool = False
    database_echo: bool = False

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Auth / Cookie / CSRF / JWT foundation settings
    jwt_signing_key: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    access_token_ttl_minutes: int = Field(default=15, ge=5, le=120)
    refresh_token_ttl_days: int = Field(default=14, ge=1, le=90)
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cookie_domain: str | None = None
    access_cookie_name: str = "cm_access_token"
    refresh_cookie_name: str = "cm_refresh_token"
    csrf_cookie_name: str = "cm_csrf_token"
    csrf_header_name: str = "X-CSRF-Token"

    # Graph API version used by Meta integrations.
    instagram_app_id: str | None = None
    instagram_app_secret: str | None = None
    instagram_redirect_uri: str | None = None
    instagram_api_version: str = "v27.0"
    instagram_scopes: str = "instagram_business_basic,instagram_business_manage_insights"

    # Facebook Login for Business Unified Login configuration.
    meta_app_id: str | None = None
    meta_app_secret: str | None = None
    meta_login_config_id: str | None = None
    meta_redirect_uri: str | None = None

    # Optional public Instagram data provider (separate from Meta OAuth).
    hikerapi_token: str | None = None
    hikerapi_base_url: str = "https://api.hikerapi.com"

    # Token encryption vault (MultiFernet) & compliance hashing
    token_encryption_key: str | None = None
    token_encryption_previous_keys: str = ""
    token_encryption_key_version: str = "v1"
    data_deletion_hash_pepper: str | None = None

    # Single Super Admin owner Instagram ID allowlist (AD-015)
    admin_ig_user_ids: str = ""

    # Data collection / upload guardrails (Milestone 1)
    ingestion_max_upload_bytes: int = Field(
        default=2 * 1024 * 1024,
        ge=1024,
        le=20 * 1024 * 1024,
    )
    ingestion_max_rows: int = Field(default=5000, ge=1, le=50000)

    # CreatorMitra platform authentication (Milestone 2B.1 - 2B.3 Blueprint Option 1)
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str | None = None
    google_jwks_url: str = "https://www.googleapis.com/oauth2/v3/certs"
    google_issuer: str = "https://accounts.google.com"
    google_jwks_cache_ttl_seconds: int = Field(default=300, ge=30, le=3600)
    email_provider: Literal["disabled", "in_memory", "resend", "postmark", "smtp"] = "disabled"
    email_from_address: str | None = None
    email_api_key: str | None = None
    email_smtp_host: str | None = None
    email_smtp_port: int = Field(default=587, ge=1, le=65535)
    email_smtp_username: str | None = None
    email_smtp_password: str | None = None
    email_smtp_use_tls: bool = True
    email_smtp_use_ssl: bool = False
    email_timeout_seconds: float = Field(default=10.0, ge=1.0, le=60.0)
    email_max_retries: int = Field(default=3, ge=0, le=5)
    email_retry_base_delay_seconds: float = Field(default=0.5, ge=0.0, le=10.0)
    frontend_base_url: str = "http://localhost:3000"
    email_verification_ttl_hours: int = Field(default=24, ge=1, le=168)
    email_verification_required: bool = True
    password_reset_ttl_minutes: int = Field(default=30, ge=5, le=120)

    # AI Growth Strategy Provider Abstraction (Milestone 5)
    ai_provider: Literal["deterministic", "gemini", "openai"] = "deterministic"
    ai_model: str = "gemini-2.5-flash"
    ai_gemini_api_key: str | None = None
    ai_openai_api_key: str | None = None
    ai_timeout_seconds: float = Field(default=20.0, ge=1.0, le=120.0)
    ai_max_retries: int = Field(default=2, ge=0, le=5)
    ai_max_output_tokens: int = Field(default=2048, ge=256, le=8192)
    ai_enable_fallback: bool = True

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        """Ensure a non-empty database DSN is configured with supported async scheme."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("DATABASE_URL must not be empty.")
        parts = urlsplit(cleaned)
        scheme = normalize_asyncpg_scheme(parts.scheme)
        if scheme not in {"postgresql+asyncpg", "sqlite", "sqlite+aiosqlite"}:
            raise ValueError(
                f"Unsupported DATABASE_URL scheme '{parts.scheme}'. "
                "Use postgresql+asyncpg or sqlite."
            )
        return urlunsplit((scheme, parts.netloc, parts.path, parts.query, parts.fragment))

    @field_validator("direct_database_url")
    @classmethod
    def validate_direct_database_url(cls, value: str | None) -> str | None:
        """Normalize optional DIRECT_DATABASE_URL and prohibit Transaction Pooler port 6543."""
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        parsed = parse_database_url(cleaned)
        if parsed.scheme not in {"postgresql+asyncpg", "sqlite", "sqlite+aiosqlite"}:
            raise ValueError(
                f"Unsupported DIRECT_DATABASE_URL scheme '{parsed.scheme}'."
            )
        if parsed.port == 6543:
            raise ValueError(
                "DIRECT_DATABASE_URL must not use Transaction Pooler port 6543; "
                "use Direct Connection (:5432) or Session Pooler (:5432) fallback."
            )
        parts = urlsplit(cleaned)
        return urlunsplit(
            (parsed.scheme, parts.netloc, parts.path, parts.query, parts.fragment)
        )

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, value: str) -> str:
        """Reject wildcard origins and require explicit http/https schemes."""
        origins = [item.strip().rstrip("/") for item in value.split(",") if item.strip()]
        if not origins:
            raise ValueError("CORS_ORIGINS must define at least one explicit origin.")
        for origin in origins:
            if origin == "*" or "*" in origin:
                raise ValueError("Wildcard CORS origins are prohibited.")
            if not origin.startswith(("http://", "https://")):
                raise ValueError(f"Invalid CORS origin scheme: {origin}")
        return ",".join(origins)

    @field_validator("cors_allowed_methods", "cors_allowed_headers")
    @classmethod
    def validate_no_wildcard_allowlists(cls, value: str) -> str:
        """Prohibit wildcard CORS methods and headers."""
        items = [item.strip() for item in value.split(",") if item.strip()]
        if not items or any(item == "*" for item in items):
            raise ValueError("Wildcard CORS methods/headers ('*') are prohibited.")
        return ",".join(items)

    @field_validator(
        "access_cookie_name",
        "refresh_cookie_name",
        "csrf_cookie_name",
        "csrf_header_name",
    )
    @classmethod
    def validate_non_empty_cookie_or_header_name(cls, value: str) -> str:
        """Ensure configured cookie and CSRF header names are non-empty."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Cookie and CSRF header names must not be empty.")
        return cleaned

    @field_validator(
        "instagram_app_id",
        "instagram_app_secret",
        "meta_app_id",
        "meta_app_secret",
        "meta_login_config_id",
        "hikerapi_token",
        "data_deletion_hash_pepper",
        "google_client_id",
        "google_client_secret",
        "email_from_address",
        "email_api_key",
        "email_smtp_host",
        "email_smtp_username",
        "email_smtp_password",
        "ai_gemini_api_key",
        "ai_openai_api_key",
    )
    @classmethod
    def normalize_optional_secret_or_id(cls, value: str | None) -> str | None:
        """Normalize blank optional strings to None."""
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("google_redirect_uri")
    @classmethod
    def validate_google_redirect_uri(cls, value: str | None) -> str | None:
        """Validate optional GOOGLE_REDIRECT_URI syntax when provided."""
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        parsed = urlsplit(cleaned)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
            raise ValueError("GOOGLE_REDIRECT_URI must be a valid http/https URL.")
        return cleaned

    @field_validator("google_jwks_url", "frontend_base_url")
    @classmethod
    def validate_http_urls(cls, value: str) -> str:
        """Validate required HTTP/HTTPS URL settings."""
        cleaned = value.strip()
        parsed = urlsplit(cleaned)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
            raise ValueError(f"Invalid HTTP/HTTPS URL configuration: {value}")
        return cleaned

    @field_validator("instagram_redirect_uri")
    @classmethod
    def validate_instagram_redirect_uri(cls, value: str | None) -> str | None:
        """Validate optional INSTAGRAM_REDIRECT_URI syntax when provided."""
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        parsed = urlsplit(cleaned)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
            raise ValueError("INSTAGRAM_REDIRECT_URI must be a valid http/https URL.")
        return cleaned

    @field_validator("meta_redirect_uri")
    @classmethod
    def validate_meta_redirect_uri(cls, value: str | None) -> str | None:
        """Validate optional META_REDIRECT_URI as an HTTPS callback URL."""
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        parsed = urlsplit(cleaned)
        if parsed.scheme.lower() != "https" or not parsed.netloc:
            raise ValueError("META_REDIRECT_URI must be a valid https URL.")
        return cleaned

    @field_validator("hikerapi_base_url")
    @classmethod
    def validate_hikerapi_base_url(cls, value: str) -> str:
        """Require an HTTPS HikerAPI base URL with no embedded credentials or query."""
        cleaned = value.strip()
        parsed = urlsplit(cleaned)
        if (
            parsed.scheme.lower() != "https"
            or not parsed.netloc
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(
                "HIKERAPI_BASE_URL must be an HTTPS origin with no credentials or query."
            )
        return cleaned.rstrip("/")

    @field_validator("instagram_api_version")
    @classmethod
    def validate_instagram_api_version(cls, value: str) -> str:
        """Validate Meta/Instagram Graph API version format (e.g., v27.0)."""
        cleaned = value.strip()
        if not re.fullmatch(r"v\d+\.\d+", cleaned):
            raise ValueError("INSTAGRAM_API_VERSION must match format 'v<major>.<minor>'.")
        return cleaned

    @field_validator("instagram_scopes")
    @classmethod
    def validate_instagram_scopes(cls, value: str) -> str:
        """Validate comma-separated Instagram Login permissions."""
        scopes = [item.strip() for item in value.split(",") if item.strip()]
        if not scopes or any(any(ch.isspace() for ch in s) for s in scopes):
            raise ValueError("INSTAGRAM_SCOPES must be a valid comma-separated list.")
        if "instagram_business_basic" not in scopes:
            raise ValueError("INSTAGRAM_SCOPES must include 'instagram_business_basic'.")
        return ",".join(scopes)

    @field_validator("token_encryption_key")
    @classmethod
    def validate_token_encryption_key(cls, value: str | None) -> str | None:
        """Validate optional primary Fernet key format whenever configured."""
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        return validate_fernet_key_format(cleaned, "TOKEN_ENCRYPTION_KEY")

    @field_validator("token_encryption_previous_keys")
    @classmethod
    def validate_token_encryption_previous_keys(cls, value: str) -> str:
        """Validate comma-separated previous Fernet keys for MultiFernet rotation."""
        raw_keys = [item.strip() for item in value.split(",") if item.strip()]
        validated = [
            validate_fernet_key_format(raw_key, "TOKEN_ENCRYPTION_PREVIOUS_KEYS")
            for raw_key in raw_keys
        ]
        return ",".join(validated)

    @field_validator("token_encryption_key_version")
    @classmethod
    def validate_token_encryption_key_version(cls, value: str) -> str:
        """Validate non-empty encryption key version tag fitting DB VARCHAR(32)."""
        cleaned = value.strip()
        if not cleaned or len(cleaned) > 32:
            raise ValueError(
                "TOKEN_ENCRYPTION_KEY_VERSION must be between 1 and 32 characters."
            )
        return cleaned

    @field_validator("admin_ig_user_ids")
    @classmethod
    def validate_admin_ig_user_ids(cls, value: str) -> str:
        """Enforce single Super Admin numeric Instagram user ID allowlist (AD-015)."""
        ids = [item.strip() for item in value.split(",") if item.strip()]
        if len(ids) > 1:
            raise ValueError(
                "ADMIN_IG_USER_IDS permits at most one owner Instagram user ID per AD-015."
            )
        for ig_id in ids:
            if not ig_id.isdigit():
                raise ValueError("ADMIN_IG_USER_IDS entries must be numeric Instagram user IDs.")
        return ",".join(ids)

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        """Fail closed on startup if staging/production uses weak or dev-fallback configuration."""
        if (
            self.app_env == "development"
            and "email_verification_required" not in self.model_fields_set
        ):
            database_host = parse_database_url(self.database_url).host
            self.email_verification_required = database_host not in LOCAL_DEV_DB_HOSTS
        if self.app_env in {"staging", "production"} and not self.email_verification_required:
            raise ValueError("Email verification cannot be disabled in staging/production.")
        if not self.email_verification_required:
            database_host = parse_database_url(self.database_url).host
            if database_host not in LOCAL_DEV_DB_HOSTS:
                raise ValueError(
                    "Email verification can only be disabled with a local development database."
                )

        if self.app_env in {"staging", "production"}:
            key = self.jwt_signing_key.strip()
            lowered_key = key.lower()
            if len(key) < 32 or any(
                marker in lowered_key for marker in INSECURE_PLACEHOLDER_MARKERS
            ):
                raise ValueError(
                    "JWT_SIGNING_KEY must be an explicit secret of at least 32 characters "
                    "in staging/production."
                )

            for label, db_url in (
                ("DATABASE_URL", self.database_url),
                ("DIRECT_DATABASE_URL", self.direct_database_url),
            ):
                if db_url is None:
                    continue
                lowered_url = db_url.lower()
                if any(marker in lowered_url for marker in DEV_DB_CREDENTIAL_MARKERS):
                    raise ValueError(
                        f"Default/placeholder database credentials are prohibited for {label} "
                        "in staging/production."
                    )
                parsed = parse_database_url(db_url)
                if parsed.scheme != "postgresql+asyncpg":
                    raise ValueError(
                        f"{label} must use PostgreSQL (postgresql+asyncpg) in staging/production."
                    )
                if parsed.host is None or parsed.host in LOCAL_DEV_DB_HOSTS:
                    raise ValueError(
                        f"Localhost/dev database host is prohibited for {label} "
                        "in staging/production."
                    )
                if parsed.ssl_mode == "disable":
                    raise ValueError(
                        f"SSL cannot be disabled in {label} in staging/production."
                    )
                if (
                    self.database_ssl_mode != "require"
                    and parsed.ssl_mode not in SSL_REQUIRED_MODES
                ):
                    raise ValueError(
                        "DATABASE_SSL_MODE=require (or sslmode=require) is mandatory "
                        "in staging/production."
                    )

            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in staging/production.")

            if any(origin.startswith("http://") for origin in self.cors_origins_list):
                raise ValueError("All CORS_ORIGINS must use https:// in staging/production.")

            if self.app_debug:
                raise ValueError("APP_DEBUG must be false in staging/production.")

            redis_parts = urlsplit(self.redis_url.strip())
            redis_host = redis_parts.hostname.lower() if redis_parts.hostname else None
            if (
                redis_parts.scheme.lower() not in {"redis", "rediss"}
                or redis_host is None
                or redis_host in LOCAL_DEV_DB_HOSTS
            ):
                raise ValueError(
                    "REDIS_URL must point to a non-local redis:// or rediss:// host "
                    "in staging/production."
                )

            instagram_oauth_fields = (
                self.instagram_app_id,
                self.instagram_app_secret,
                self.instagram_redirect_uri,
            )
            meta_oauth_fields = (
                self.meta_app_id,
                self.meta_app_secret,
                self.meta_login_config_id,
                self.meta_redirect_uri,
            )
            instagram_oauth_configured = any(instagram_oauth_fields)
            meta_oauth_configured = any(meta_oauth_fields)

            if not instagram_oauth_configured and not meta_oauth_configured:
                raise ValueError(
                    "Configure a complete INSTAGRAM_* integration or META_* Unified Login "
                    "integration in staging/production."
                )

            if instagram_oauth_configured:
                ensure_non_placeholder_secret(self.instagram_app_id, "INSTAGRAM_APP_ID")
                ensure_non_placeholder_secret(
                    self.instagram_app_secret, "INSTAGRAM_APP_SECRET", min_length=16
                )
                if not self.instagram_redirect_uri:
                    raise ValueError(
                        "INSTAGRAM_REDIRECT_URI is required when the INSTAGRAM_* "
                        "integration is configured."
                    )
                redirect_parts = urlsplit(self.instagram_redirect_uri)
                redirect_host = (
                    redirect_parts.hostname.lower() if redirect_parts.hostname else None
                )
                if (
                    redirect_parts.scheme.lower() != "https"
                    or redirect_host is None
                    or redirect_host in LOCAL_DEV_DB_HOSTS
                ):
                    raise ValueError(
                        "INSTAGRAM_REDIRECT_URI must use a non-local https:// origin "
                        "in staging/production."
                    )

            if meta_oauth_configured:
                ensure_non_placeholder_secret(
                    self.meta_app_secret, "META_APP_SECRET", min_length=16
                )
                ensure_non_placeholder_secret(self.meta_app_id, "META_APP_ID")
                ensure_non_placeholder_secret(
                    self.meta_login_config_id, "META_LOGIN_CONFIG_ID"
                )
                if not self.meta_redirect_uri:
                    raise ValueError(
                        "META_REDIRECT_URI is required when the META_* Unified Login "
                        "integration is configured."
                    )
                meta_redirect_parts = urlsplit(self.meta_redirect_uri)
                meta_redirect_host = (
                    meta_redirect_parts.hostname.lower()
                    if meta_redirect_parts.hostname
                    else None
                )
                if (
                    meta_redirect_parts.scheme.lower() != "https"
                    or meta_redirect_host is None
                    or meta_redirect_host in LOCAL_DEV_DB_HOSTS
                ):
                    raise ValueError(
                        "META_REDIRECT_URI must use a non-local https:// origin "
                        "in staging/production."
                    )

            ensure_non_placeholder_secret(self.token_encryption_key, "TOKEN_ENCRYPTION_KEY")
            ensure_non_placeholder_secret(
                self.data_deletion_hash_pepper,
                "DATA_DELETION_HASH_PEPPER",
                min_length=32,
            )

            google_fields = (
                self.google_client_id,
                self.google_client_secret,
                self.google_redirect_uri,
            )
            if any(field is not None for field in google_fields):
                ensure_non_placeholder_secret(self.google_client_id, "GOOGLE_CLIENT_ID")
                ensure_non_placeholder_secret(
                    self.google_client_secret, "GOOGLE_CLIENT_SECRET", min_length=16
                )
                if not self.google_redirect_uri:
                    raise ValueError(
                        "GOOGLE_REDIRECT_URI is required when Google OAuth is configured."
                    )

            if self.google_redirect_uri:
                g_parts = urlsplit(self.google_redirect_uri)
                g_host = g_parts.hostname.lower() if g_parts.hostname else None
                if (
                    g_parts.scheme.lower() != "https"
                    or g_host is None
                    or g_host in LOCAL_DEV_DB_HOSTS
                ):
                    raise ValueError(
                        "GOOGLE_REDIRECT_URI must use a non-local https:// origin "
                        "in staging/production."
                    )

            if self.google_issuer not in {"https://accounts.google.com", "accounts.google.com"}:
                raise ValueError(
                    "GOOGLE_ISSUER must match official Google OIDC issuer in staging/production."
                )

            if urlsplit(self.google_jwks_url).scheme.lower() != "https":
                raise ValueError("GOOGLE_JWKS_URL must use https:// in staging/production.")

            if self.email_api_key is not None:
                ensure_non_placeholder_secret(
                    self.email_api_key, "EMAIL_API_KEY", min_length=16
                )
            if self.email_smtp_password is not None:
                ensure_non_placeholder_secret(
                    self.email_smtp_password, "EMAIL_SMTP_PASSWORD", min_length=8
                )
            if self.ai_gemini_api_key is not None:
                ensure_non_placeholder_secret(
                    self.ai_gemini_api_key, "AI_GEMINI_API_KEY", min_length=16
                )
            if self.ai_openai_api_key is not None:
                ensure_non_placeholder_secret(
                    self.ai_openai_api_key, "AI_OPENAI_API_KEY", min_length=16
                )

        google_fields = (
            self.google_client_id,
            self.google_client_secret,
            self.google_redirect_uri,
        )
        google_any = any(field is not None for field in google_fields)
        google_all = all(field is not None for field in google_fields)
        if google_any and not google_all:
            raise ValueError(
                "GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and GOOGLE_REDIRECT_URI "
                "must all be configured together."
            )

        if self.email_provider == "smtp":
            if not self.email_from_address or not self.email_smtp_host:
                raise ValueError(
                    "EMAIL_FROM_ADDRESS and EMAIL_SMTP_HOST are required when EMAIL_PROVIDER=smtp."
                )
            if self.email_smtp_use_tls and self.email_smtp_use_ssl:
                raise ValueError(
                    "EMAIL_SMTP_USE_TLS and EMAIL_SMTP_USE_SSL are mutually exclusive."
                )

        return self

    @property
    def effective_migrations_url(self) -> str:
        """Return DIRECT_DATABASE_URL for Alembic migrations when set, else DATABASE_URL."""
        return self.direct_database_url or self.database_url

    def ssl_required_for(self, raw_url: str) -> bool:
        """Determine whether TLS/SSL must be passed via asyncpg connect_args."""
        parsed = parse_database_url(raw_url)
        if parsed.scheme != "postgresql+asyncpg":
            return False
        if parsed.ssl_mode in SSL_REQUIRED_MODES:
            return True
        if parsed.ssl_mode == "disable":
            return False
        return self.database_ssl_mode == "require"

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse configured origins and include the exact HTTPS local dev origin."""
        origins = [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
        local_https_origin = "https://localhost:3000"
        if self.app_env == "development" and local_https_origin not in origins:
            origins.append(local_https_origin)
        return origins

    @property
    def cors_allowed_methods_list(self) -> list[str]:
        """Parse allowed HTTP methods for CORS."""
        return [method.strip().upper() for method in self.cors_allowed_methods.split(",") if method]

    @property
    def cors_allowed_headers_list(self) -> list[str]:
        """Parse allowed HTTP headers for CORS."""
        return [header.strip() for header in self.cors_allowed_headers.split(",") if header]

    @property
    def instagram_scopes_list(self) -> list[str]:
        """Parse configured Instagram OAuth scopes cleanly."""
        return [scope.strip() for scope in self.instagram_scopes.split(",") if scope.strip()]

    @property
    def token_encryption_key_ring(self) -> list[str]:
        """Return ordered Fernet keys [active, *previous] for MultiFernet initialization."""
        keys: list[str] = []
        if self.token_encryption_key:
            keys.append(self.token_encryption_key)
        for prev in self.token_encryption_previous_keys.split(","):
            cleaned = prev.strip()
            if cleaned:
                keys.append(cleaned)
        return keys

    @property
    def admin_ig_user_id_set(self) -> frozenset[str]:
        """Return validated single-owner Instagram user ID allowlist (AD-015)."""
        return frozenset(item.strip() for item in self.admin_ig_user_ids.split(",") if item.strip())

    @property
    def owner_admin_ig_user_id(self) -> str | None:
        """Return the configured single Super Admin Instagram user ID if present."""
        return next(iter(self.admin_ig_user_id_set), None)


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
