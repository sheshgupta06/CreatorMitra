
"""Unit tests for Pydantic environment configuration, database URL parsing, and pooling."""

from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError
from sqlalchemy.pool import NullPool

from app.core.config import Settings, parse_database_url
from app.database.session import (
    build_asyncpg_connect_args,
    build_sqlalchemy_engine_options,
    create_engine_from_settings,
)
from tests.conftest import build_isolated_settings as make_isolated_settings


def test_settings_defaults_and_cors_parsing() -> None:
    settings = make_isolated_settings(
        app_env="development",
        cors_origins="http://localhost:3000/, https://app.creatormitra.com ",
    )
    assert settings.api_v1_prefix == "/api/v1"
    assert settings.access_cookie_name == "cm_access_token"
    assert settings.refresh_cookie_name == "cm_refresh_token"
    assert settings.csrf_cookie_name == "cm_csrf_token"
    assert settings.database_ssl_mode == "disable"
    assert settings.database_use_transaction_pooler is False
    assert settings.effective_migrations_url == settings.database_url
    assert settings.cors_origins_list == [
        "http://localhost:3000",
        "https://app.creatormitra.com",
        "https://localhost:3000",
    ]
    assert "*" not in settings.cors_allowed_methods_list
    assert "*" not in settings.cors_allowed_headers_list


def test_https_localhost_origin_is_added_only_in_development() -> None:
    development_settings = make_isolated_settings(
        app_env="development",
        cors_origins="http://127.0.0.1:3000",
    )
    test_settings = make_isolated_settings(
        app_env="test",
        cors_origins="http://127.0.0.1:3000",
    )

    assert development_settings.cors_origins_list == [
        "http://127.0.0.1:3000",
        "https://localhost:3000",
    ]
    assert "https://localhost:3000" not in test_settings.cors_origins_list


def test_email_verification_is_development_only_opt_out() -> None:
    development_settings = make_isolated_settings(app_env="development")
    explicit_development_settings = make_isolated_settings(
        app_env="development",
        email_verification_required=True,
    )
    test_settings = make_isolated_settings(app_env="test")

    assert development_settings.email_verification_required is False
    assert explicit_development_settings.email_verification_required is True
    assert test_settings.email_verification_required is True

    with pytest.raises(ValidationError, match="Email verification cannot be disabled"):
        make_isolated_settings(app_env="production", email_verification_required=False)

    with pytest.raises(ValidationError, match="local development database"):
        make_isolated_settings(
            app_env="development",
            email_verification_required=False,
            database_url=(
                "postgresql+asyncpg://local-user:local-password@db.example.test:5432/"
                "creatormitra_test"
            ),
        )


def test_settings_rejects_empty_or_invalid_database_url() -> None:
    with pytest.raises(ValidationError):
        make_isolated_settings(database_url="   ")
    with pytest.raises(ValidationError):
        make_isolated_settings(database_url="mysql+aiomysql://user:pass@db.example.com:3306/app")


def test_database_url_normalization_and_libpq_ssl_stripping() -> None:
    settings = make_isolated_settings(
        app_env="development",
        database_url=(
            "postgres://postgres.projref:secretpw@aws-0-us-east-1.pooler.supabase.com:5432"
            "/postgres?sslmode=require&application_name=creatormitra"
        ),
    )
    assert settings.database_url.startswith("postgresql+asyncpg://")

    parsed = parse_database_url(settings.database_url)
    assert parsed.scheme == "postgresql+asyncpg"
    assert parsed.host == "aws-0-us-east-1.pooler.supabase.com"
    assert parsed.port == 5432
    assert parsed.ssl_mode == "require"
    assert "sslmode=" not in parsed.url
    assert "application_name=creatormitra" in parsed.url
    assert settings.ssl_required_for(settings.database_url) is True


def test_direct_database_url_precedence_and_pooler_port_guard() -> None:
    session_pooler = (
        "postgresql+asyncpg://postgres.projref:secretpw@aws-0-us-east-1.pooler.supabase.com:5432"
        "/postgres"
    )
    direct_conn = "postgresql://postgres:secretpw@db.projref.supabase.co:5432/postgres"
    settings = make_isolated_settings(
        app_env="development",
        database_url=session_pooler,
        direct_database_url=direct_conn,
        database_ssl_mode="require",
    )
    assert settings.effective_migrations_url.startswith(
        "postgresql+asyncpg://postgres:secretpw@db.projref.supabase.co:5432/postgres"
    )

    blank_direct = make_isolated_settings(app_env="development", direct_database_url="   ")
    assert blank_direct.direct_database_url is None
    assert blank_direct.effective_migrations_url == blank_direct.database_url

    with pytest.raises(ValidationError, match="6543"):
        make_isolated_settings(
            app_env="development",
            direct_database_url=(
                "postgresql+asyncpg://postgres.projref:secretpw@"
                "aws-0-us-east-1.pooler.supabase.com:6543/postgres"
            ),
        )


def test_session_pooler_vs_transaction_pooler_and_migrations_engine_options() -> None:
    session_settings = make_isolated_settings(
        app_env="development",
        database_url=(
            "postgresql+asyncpg://postgres.projref:secretpw@aws-0-us-east-1.pooler.supabase.com:5432"
            "/postgres"
        ),
        direct_database_url="postgresql+asyncpg://postgres:secretpw@db.projref.supabase.co:5432/postgres",
        database_ssl_mode="require",
        database_pool_size=6,
        database_max_overflow=8,
        database_pool_recycle=1200,
    )
    clean_runtime_url, runtime_opts = build_sqlalchemy_engine_options(session_settings)
    assert "sslmode=" not in clean_runtime_url
    assert runtime_opts["connect_args"] == {"ssl": "require"}
    assert runtime_opts["pool_size"] == 6
    assert runtime_opts["max_overflow"] == 8
    assert runtime_opts["pool_recycle"] == 1200
    assert "poolclass" not in runtime_opts

    clean_mig_url, mig_opts = build_sqlalchemy_engine_options(
        session_settings,
        session_settings.effective_migrations_url,
        force_null_pool=True,
    )
    assert "db.projref.supabase.co:5432" in clean_mig_url
    assert mig_opts["poolclass"] is NullPool
    assert mig_opts["connect_args"] == {"ssl": "require"}
    assert "pool_size" not in mig_opts

    tx_settings = make_isolated_settings(
        app_env="development",
        database_url=(
            "postgresql+asyncpg://postgres.projref:secretpw@aws-0-us-east-1.pooler.supabase.com:6543"
            "/postgres"
        ),
        database_ssl_mode="require",
    )
    _, tx_opts = build_sqlalchemy_engine_options(tx_settings)
    assert tx_opts["poolclass"] is NullPool
    assert tx_opts["connect_args"] == {
        "ssl": "require",
        "statement_cache_size": 0,
        "prepared_statement_cache_size": 0,
    }
    assert "pool_size" not in tx_opts

    tx_flag_settings = make_isolated_settings(
        app_env="development",
        database_url=(
            "postgresql+asyncpg://postgres.projref:secretpw@aws-0-us-east-1.pooler.supabase.com:5432"
            "/postgres"
        ),
        database_ssl_mode="require",
        database_use_transaction_pooler=True,
    )
    assert build_asyncpg_connect_args(tx_flag_settings, tx_flag_settings.database_url) == {
        "ssl": "require",
        "statement_cache_size": 0,
        "prepared_statement_cache_size": 0,
    }

    local_settings = make_isolated_settings(app_env="development")
    _, local_opts = build_sqlalchemy_engine_options(local_settings)
    assert "connect_args" not in local_opts
    assert local_opts["pool_size"] == 5

    # Verify engine construction succeeds cleanly with Session Pooler and SSL options.
    engine = create_engine_from_settings(session_settings)
    assert engine.url.host == "aws-0-us-east-1.pooler.supabase.com"


def test_settings_rejects_wildcard_cors_origins_methods_and_headers() -> None:
    with pytest.raises(ValidationError):
        make_isolated_settings(cors_origins="*")
    with pytest.raises(ValidationError):
        make_isolated_settings(cors_allowed_methods="*")
    with pytest.raises(ValidationError):
        make_isolated_settings(cors_allowed_headers="Authorization,*")


def test_production_rejects_weak_secrets_dev_db_and_insecure_cookies() -> None:
    with pytest.raises(ValidationError, match="JWT_SIGNING_KEY"):
        make_isolated_settings(
            app_env="production",
            jwt_signing_key="short-or-change-me",
            database_url="postgresql+asyncpg://produser:strongpass@aws-0-us-east-1.pooler.supabase.com:5432/postgres",
            database_ssl_mode="require",
            cors_origins="https://app.creatormitra.com",
            cookie_secure=True,
        )

    with pytest.raises(ValidationError, match="database credentials"):
        make_isolated_settings(
            app_env="production",
            jwt_signing_key="a" * 40,
            database_url="postgresql+asyncpg://creatormitra:creatormitra@aws-0-us-east-1.pooler.supabase.com:5432/postgres",
            database_ssl_mode="require",
            cors_origins="https://app.creatormitra.com",
            cookie_secure=True,
        )

    with pytest.raises(ValidationError, match="Localhost/dev database host"):
        make_isolated_settings(
            app_env="production",
            jwt_signing_key="a" * 40,
            database_url="postgresql+asyncpg://produser:strongpass@localhost:5432/prod",
            database_ssl_mode="require",
            cors_origins="https://app.creatormitra.com",
            cookie_secure=True,
        )

    with pytest.raises(ValidationError, match="DATABASE_SSL_MODE=require"):
        make_isolated_settings(
            app_env="production",
            jwt_signing_key="a" * 40,
            database_url="postgresql+asyncpg://produser:strongpass@aws-0-us-east-1.pooler.supabase.com:5432/postgres",
            database_ssl_mode="disable",
            cors_origins="https://app.creatormitra.com",
            cookie_secure=True,
        )

    with pytest.raises(ValidationError, match="PostgreSQL"):
        make_isolated_settings(
            app_env="production",
            jwt_signing_key="a" * 40,
            database_url="sqlite+aiosqlite:///:memory:",
            database_ssl_mode="require",
            cors_origins="https://app.creatormitra.com",
            cookie_secure=True,
        )

    with pytest.raises(ValidationError, match="COOKIE_SECURE"):
        make_isolated_settings(
            app_env="staging",
            jwt_signing_key="x" * 40,
            database_url="postgresql+asyncpg://produser:strongpass@aws-0-us-east-1.pooler.supabase.com:5432/postgres",
            database_ssl_mode="require",
            cors_origins="https://staging.creatormitra.com",
            cookie_secure=False,
        )

    with pytest.raises(ValidationError, match="https://"):
        make_isolated_settings(
            app_env="production",
            jwt_signing_key="x" * 40,
            database_url="postgresql+asyncpg://produser:strongpass@aws-0-us-east-1.pooler.supabase.com:5432/postgres",
            database_ssl_mode="require",
            cors_origins="http://app.creatormitra.com",
            cookie_secure=True,
        )


def test_production_accepts_hardened_configuration() -> None:
    fernet_key = Fernet.generate_key().decode("ascii")
    settings = make_isolated_settings(
        app_env="production",
        jwt_signing_key="prod-9f8e7d6c5b4a3210-very-strong-random-key",
        database_url=(
            "postgresql+asyncpg://postgres.projref:strongpass@"
            "aws-0-us-east-1.pooler.supabase.com:5432/postgres"
        ),
        direct_database_url="postgresql+asyncpg://postgres:strongpass@db.projref.supabase.co:5432/postgres",
        database_ssl_mode="require",
        redis_url="rediss://redis.internal.creatormitra.com:6380/0",
        cors_origins="https://app.creatormitra.com",
        cookie_secure=True,
        instagram_app_id="123456789012345",
        instagram_app_secret="9a8b7c6d5e4f32109876543210abcdef",
        instagram_redirect_uri="https://app.creatormitra.com/api/v1/auth/instagram/callback",
        token_encryption_key=fernet_key,
        data_deletion_hash_pepper="pepper-9f8e7d6c5b4a3210-very-strong-random-key",
        admin_ig_user_ids="178414000012345",
    )
    assert settings.app_env == "production"
    assert settings.email_verification_required is True
    assert settings.cookie_secure is True
    assert settings.database_ssl_mode == "require"
    assert "db.projref.supabase.co:5432" in settings.effective_migrations_url
    assert settings.owner_admin_ig_user_id == "178414000012345"
    assert settings.token_encryption_key_ring == [fernet_key]


def test_production_accepts_unified_login_without_legacy_instagram_credentials() -> None:
    fernet_key = Fernet.generate_key().decode("ascii")
    settings = make_isolated_settings(
        app_env="production",
        jwt_signing_key="prod-9f8e7d6c5b4a3210-very-strong-random-key",
        database_url=(
            "postgresql+asyncpg://postgres.projref:strongpass@"
            "aws-0-us-east-1.pooler.supabase.com:5432/postgres"
        ),
        database_ssl_mode="require",
        redis_url="rediss://redis.internal.creatormitra.com:6380/0",
        cors_origins="https://app.creatormitra.com",
        cookie_secure=True,
        meta_app_id="123456789012345",
        meta_app_secret="meta-secret-9a8b7c6d5e4f3210",
        meta_login_config_id="123456789012345",
        meta_redirect_uri="https://app.creatormitra.com/api/v1/auth/instagram/callback",
        token_encryption_key=fernet_key,
        data_deletion_hash_pepper="pepper-9f8e7d6c5b4a3210-very-strong-random-key",
    )

    assert settings.meta_login_config_id == "123456789012345"
    assert settings.instagram_app_id is None


def test_unit_settings_isolated_from_dotenv_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify unit tests using _env_file=None ignore a local .env configuring Supabase SSL."""
    dotenv_file = tmp_path / ".env"
    dotenv_file.write_text(
        "\n".join(
            [
                "DATABASE_URL=postgresql+asyncpg://postgres.demo:demopass@aws-0-ap-southeast-2.pooler.supabase.com:5432/postgres",
                "DATABASE_SSL_MODE=require",
                "CORS_ORIGINS=https://app.creatormitra.com",
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DIRECT_DATABASE_URL", raising=False)

    env_backed = Settings()
    assert env_backed.database_ssl_mode == "require"
    assert "pooler.supabase.com" in env_backed.database_url

    isolated = make_isolated_settings(app_env="development")
    assert isolated.database_ssl_mode == "disable"
    assert "localhost:5432/creatormitra" in isolated.database_url
    assert isolated.cors_origins == "http://localhost:3000"


def test_settings_rejects_empty_cookie_or_csrf_names() -> None:
    with pytest.raises(ValidationError):
        make_isolated_settings(access_cookie_name="   ")
    with pytest.raises(ValidationError):
        make_isolated_settings(refresh_cookie_name="")
    with pytest.raises(ValidationError):
        make_isolated_settings(csrf_cookie_name="  ")


def test_instagram_vault_and_admin_settings_validation() -> None:
    defaults = make_isolated_settings(app_env="development")
    assert defaults.instagram_api_version == "v27.0"
    assert defaults.meta_redirect_uri is None
    assert defaults.instagram_scopes_list == [
        "instagram_business_basic",
        "instagram_business_manage_insights",
    ]
    assert defaults.token_encryption_key_version == "v1"
    assert defaults.token_encryption_key_ring == []
    assert defaults.owner_admin_ig_user_id is None

    k1 = Fernet.generate_key().decode("ascii")
    k2 = Fernet.generate_key().decode("ascii")
    ring_settings = make_isolated_settings(
        app_env="development",
        token_encryption_key=k1,
        token_encryption_previous_keys=f" {k2} ",
        admin_ig_user_ids=" 178414000099999 ",
    )
    assert ring_settings.token_encryption_key_ring == [k1, k2]
    assert ring_settings.owner_admin_ig_user_id == "178414000099999"

    with pytest.raises(ValidationError, match="INSTAGRAM_API_VERSION"):
        make_isolated_settings(instagram_api_version="27.0")

    with pytest.raises(ValidationError, match="INSTAGRAM_REDIRECT_URI"):
        make_isolated_settings(instagram_redirect_uri="ftp://app.creatormitra.com/cb")

    with pytest.raises(ValidationError, match="META_REDIRECT_URI"):
        make_isolated_settings(
            meta_redirect_uri="http://localhost:3000/api/v1/auth/instagram/callback"
        )

    with pytest.raises(ValidationError, match="instagram_business_basic"):
        make_isolated_settings(instagram_scopes="instagram_business_manage_insights")

    with pytest.raises(ValidationError, match="TOKEN_ENCRYPTION_KEY"):
        make_isolated_settings(token_encryption_key="not-a-valid-fernet-key")

    with pytest.raises(ValidationError, match="TOKEN_ENCRYPTION_PREVIOUS_KEYS"):
        make_isolated_settings(token_encryption_previous_keys=f"{k1},bad-key")

    with pytest.raises(ValidationError, match="TOKEN_ENCRYPTION_KEY_VERSION"):
        make_isolated_settings(token_encryption_key_version="   ")

    with pytest.raises(ValidationError, match="at most one"):
        make_isolated_settings(admin_ig_user_ids="178414000011111,178414000022222")

    with pytest.raises(ValidationError, match="numeric"):
        make_isolated_settings(admin_ig_user_ids="creator_handle")


def test_production_rejects_missing_or_weak_instagram_redis_vault_and_pepper() -> None:
    fernet_key = Fernet.generate_key().decode("ascii")
    base_prod: dict[str, object] = {
        "app_env": "production",
        "jwt_signing_key": "prod-9f8e7d6c5b4a3210-very-strong-random-key",
        "database_url": (
            "postgresql+asyncpg://postgres.projref:strongpass@"
            "aws-0-us-east-1.pooler.supabase.com:5432/postgres"
        ),
        "database_ssl_mode": "require",
        "redis_url": "rediss://redis.internal.creatormitra.com:6380/0",
        "cors_origins": "https://app.creatormitra.com",
        "cookie_secure": True,
        "instagram_app_id": "123456789012345",
        "instagram_app_secret": "9a8b7c6d5e4f32109876543210abcdef",
        "instagram_redirect_uri": "https://app.creatormitra.com/api/v1/auth/instagram/callback",
        "token_encryption_key": fernet_key,
        "data_deletion_hash_pepper": "pepper-9f8e7d6c5b4a3210-very-strong-random-key",
    }

    with pytest.raises(ValidationError, match="REDIS_URL"):
        make_isolated_settings(**{**base_prod, "redis_url": "redis://localhost:6379/0"})

    with pytest.raises(ValidationError, match="INSTAGRAM_APP_ID"):
        make_isolated_settings(**{**base_prod, "instagram_app_id": None})

    with pytest.raises(ValidationError, match="INSTAGRAM_APP_SECRET"):
        make_isolated_settings(**{**base_prod, "instagram_app_secret": "short"})

    with pytest.raises(ValidationError, match="INSTAGRAM_REDIRECT_URI"):
        make_isolated_settings(
            **{
                **base_prod,
                "instagram_redirect_uri": "http://app.creatormitra.com/api/v1/auth/instagram/callback",
            }
        )

    with pytest.raises(ValidationError, match="INSTAGRAM_REDIRECT_URI"):
        make_isolated_settings(
            **{
                **base_prod,
                "instagram_redirect_uri": "https://localhost:3000/api/v1/auth/instagram/callback",
            }
        )

    meta_only = {
        **base_prod,
        "instagram_app_id": None,
        "instagram_app_secret": None,
        "instagram_redirect_uri": None,
        "meta_app_id": "123456789012345",
        "meta_app_secret": "meta-secret-9a8b7c6d5e4f3210",
        "meta_login_config_id": "123456789012345",
        "meta_redirect_uri": "https://app.creatormitra.com/api/v1/auth/instagram/callback",
    }
    unified_settings = make_isolated_settings(**meta_only)
    assert unified_settings.instagram_app_id is None

    with pytest.raises(ValidationError, match="META_APP_SECRET"):
        make_isolated_settings(
            **{
                **meta_only,
                "meta_app_secret": None,
            }
        )

    with pytest.raises(ValidationError, match="META_REDIRECT_URI"):
        make_isolated_settings(
            **{
                **meta_only,
                "meta_redirect_uri": "https://localhost:3000/api/v1/auth/instagram/callback",
            }
        )

    with pytest.raises(ValidationError, match="TOKEN_ENCRYPTION_KEY"):
        make_isolated_settings(**{**base_prod, "token_encryption_key": None})

    with pytest.raises(ValidationError, match="DATA_DELETION_HASH_PEPPER"):
        make_isolated_settings(**{**base_prod, "data_deletion_hash_pepper": "too-short"})

    with pytest.raises(ValidationError, match="META_APP_SECRET"):
        make_isolated_settings(**{**base_prod, "meta_app_secret": "placeholder-secret"})
