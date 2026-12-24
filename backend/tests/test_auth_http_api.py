"""HTTP API integration & security tests for Milestone 2B.2 `/api/v1/auth/*` routes."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.v1.auth import (
    InMemoryOAuthStateStore,
    get_auth_rate_limiter,
    get_email_sender,
    get_google_oidc_client,
    get_oauth_state_store,
    get_password_service,
)
from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.database.session import create_engine_from_settings, get_db
from app.main import create_app
from app.models.core import (
    InstagramBusinessConnection,
    OAuthToken,
    SocialAccount,
    User,
    UserRole,
    UserSession,
)
from app.modules.auth.email_service import InMemoryEmailSender, build_email_sender
from app.modules.auth.google_oauth import GoogleOIDCClient
from app.modules.auth.oauth_state import OAuthStateBundle
from app.modules.auth.password_service import Argon2Parameters, PasswordService
from app.modules.auth.rate_limiter import AuthRateLimiter, InMemoryRateLimitStore, RateLimitPolicy
from app.modules.auth.token_vault import TokenVaultService
from app.modules.instagram.provider import InstagramUnifiedLoginClient
from app.modules.instagram.router import get_instagram_oauth_client
from tests.conftest import build_isolated_settings
from tests.test_database_integration import build_isolated_alembic_env, get_isolated_test_db_url
from tests.test_platform_auth import _generate_rsa_jwk_pair, _sign_google_id_token
from tests.test_rls_and_runtime_role import LOCAL_APP_ROLE_PW, build_local_runtime_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
FAST_ARGON2 = Argon2Parameters(memory_cost_kib=16384, time_cost=1, parallelism=1)
ORIGIN_HEADER = {"Origin": "http://localhost:3000"}


def _extract_token_from_url(url: str | None) -> str:
    assert url is not None
    return parse_qs(urlsplit(url).query)["token"][0]


def _make_mock_app(
    *,
    runtime_maker: async_sessionmaker[AsyncSession],
    settings: Settings,
    email_sender: InMemoryEmailSender | None,
    state_store: InMemoryOAuthStateStore,
    rate_store: InMemoryRateLimitStore,
    rate_policies: dict[str, RateLimitPolicy] | None,
    jwks: dict[str, Any],
    code_to_id_token: dict[str, str],
) -> Any:
    app = create_app(settings_override=settings)

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with runtime_maker() as session:
            yield session

    def _mock_google_http(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/token":
            parsed = {k: v[0] for k, v in parse_qs(request.content.decode("utf-8")).items()}
            tok = code_to_id_token.get(parsed.get("code", ""))
            if tok:
                return httpx.Response(200, json={"id_token": tok, "token_type": "Bearer"})
        return httpx.Response(400, json={"error": "invalid_grant"})

    google_http = httpx.AsyncClient(transport=httpx.MockTransport(_mock_google_http))
    google_client = GoogleOIDCClient(
        settings,
        http_client=google_http,
        jwks_provider=lambda _url: jwks,
    )
    pw_service = PasswordService(FAST_ARGON2)

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_password_service] = lambda: pw_service
    if email_sender is not None:
        app.dependency_overrides[get_email_sender] = lambda: email_sender
    app.dependency_overrides[get_oauth_state_store] = lambda: state_store
    app.dependency_overrides[get_auth_rate_limiter] = lambda: AuthRateLimiter(
        store=rate_store, policies=rate_policies
    )
    app.dependency_overrides[get_google_oidc_client] = lambda: google_client
    return app


@pytest.fixture()
async def auth_http_env() -> AsyncGenerator[dict[str, Any], None]:
    admin_url = get_isolated_test_db_url()
    ssl_mode = (
        "require"
        if os.environ.get("TEST_DATABASE_SSL_MODE", "disable") == "require"
        else "disable"
    )
    admin_eng = create_engine_from_settings(
        build_isolated_settings(app_env="test", database_url=admin_url, database_ssl_mode=ssl_mode)
    )
    async with admin_eng.connect() as conn:
        async with conn.begin():
            await conn.execute(
                text(
                    f"""
                    DO $$
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM pg_roles WHERE rolname = 'creatormitra_app'
                        ) THEN
                            CREATE ROLE creatormitra_app WITH
                                LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
                                PASSWORD '{LOCAL_APP_ROLE_PW}';
                        ELSE
                            ALTER ROLE creatormitra_app WITH
                                LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
                                PASSWORD '{LOCAL_APP_ROLE_PW}';
                        END IF;
                    END $$;
                    """
                )
            )

    env = build_isolated_alembic_env(admin_url)
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )

    runtime_eng = create_engine_from_settings(
        build_isolated_settings(
            app_env="test",
            database_url=build_local_runtime_url(admin_url),
            database_ssl_mode=ssl_mode,
        )
    )
    admin_maker = async_sessionmaker(admin_eng, class_=AsyncSession, expire_on_commit=False)
    runtime_maker = async_sessionmaker(runtime_eng, class_=AsyncSession, expire_on_commit=False)

    private_pem, jwks = _generate_rsa_jwk_pair()
    email_sender = InMemoryEmailSender()
    state_store = InMemoryOAuthStateStore()
    rate_store = InMemoryRateLimitStore()
    code_to_id_token: dict[str, str] = {}

    settings = build_isolated_settings(
        app_env="test",
        database_url=build_local_runtime_url(admin_url),
        database_ssl_mode=ssl_mode,
        jwt_signing_key="test-http-auth-jwt-key-at-least-32-chars",
        cors_origins="http://localhost:3000",
        cookie_secure=False,
        cookie_samesite="lax",
        google_client_id="cm-google-client-id",
        google_client_secret="cm-google-client-secret-value",
        google_redirect_uri="http://localhost:3000/api/v1/auth/google/callback",
        frontend_base_url="http://localhost:3000",
        email_provider="in_memory",
    )

    app = _make_mock_app(
        runtime_maker=runtime_maker,
        settings=settings,
        email_sender=email_sender,
        state_store=state_store,
        rate_store=rate_store,
        rate_policies=None,
        jwks=jwks,
        code_to_id_token=code_to_id_token,
    )

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield {
            "client": client,
            "app": app,
            "settings": settings,
            "admin_maker": admin_maker,
            "runtime_maker": runtime_maker,
            "email_sender": email_sender,
            "state_store": state_store,
            "rate_store": rate_store,
            "private_pem": private_pem,
            "jwks": jwks,
            "code_map": code_to_id_token,
        }

    await runtime_eng.dispose()
    await admin_eng.dispose()


async def test_email_delivery_fails_closed_when_unconfigured_or_production() -> None:
    """Unconfigured email or in_memory in production MUST fail closed 503 and never fake OK."""
    prod_in_memory = build_isolated_settings(
        app_env="production",
        app_debug=False,
        jwt_signing_key="a" * 40,
        database_url="postgresql+asyncpg://appuser:strongpw123@db.prod.example.com:5432/prod?sslmode=require",
        database_ssl_mode="require",
        redis_url="rediss://redis.prod.example.com:6379/0",
        cors_origins="https://app.creatormitra.com",
        cookie_secure=True,
        instagram_app_id="1234567890",
        instagram_app_secret="ig-prod-secret-value-123456",
        instagram_redirect_uri="https://app.creatormitra.com/api/v1/instagram/callback",
        token_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        data_deletion_hash_pepper="p" * 40,
        email_provider="in_memory",
    )
    sender = build_email_sender(prod_in_memory)
    assert sender.is_external_delivery is False
    with pytest.raises(Exception) as exc:
        sender.ensure_available()
    assert getattr(exc.value, "code", "") == "EMAIL_DELIVERY_UNAVAILABLE"

    # Also verify HTTP /signup & /forgot-password fail closed 503 when EMAIL_PROVIDER=disabled
    app = create_app(settings_override=prod_in_memory)
    fake_limiter = AuthRateLimiter(store=InMemoryRateLimitStore())
    app.dependency_overrides[get_settings] = lambda: prod_in_memory
    app.dependency_overrides[get_auth_rate_limiter] = lambda: fake_limiter
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as c:
        for path, body in (
            (
                "/api/v1/auth/signup",
                {"email": "a@example.com", "password": "StrongPassword!99"},
            ),
            ("/api/v1/auth/forgot-password", {"email": "missing@example.com"}),
            ("/api/v1/auth/resend-verification", {"email": "missing@example.com"}),
        ):
            r = await c.post(
                path,
                headers={"Origin": "https://app.creatormitra.com"},
                json=body,
            )
            assert r.status_code == 503
            assert r.json()["error"]["code"] == "EMAIL_DELIVERY_UNAVAILABLE"


async def test_instagram_unified_login_auth_state_tenant_conflict_and_disconnect(
    auth_http_env: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Exercise account linking with real PostgreSQL RLS and a mocked Meta transport."""
    caplog.set_level(logging.INFO)
    client: AsyncClient = auth_http_env["client"]
    app = auth_http_env["app"]
    settings: Settings = auth_http_env["settings"]
    admin_maker: async_sessionmaker[AsyncSession] = auth_http_env["admin_maker"]
    user_a_id = uuid.uuid4()
    user_b_id = uuid.uuid4()
    async with admin_maker() as db:
        async with db.begin():
            db.add_all(
                [
                    User(
                        id=user_a_id,
                        email=f"instagram_oauth_a_{uuid.uuid4().hex[:8]}@example.com",
                        password_hash="test-password-hash",
                        auth_provider="email",
                        is_email_verified=True,
                    ),
                    User(
                        id=user_b_id,
                        email=f"instagram_oauth_b_{uuid.uuid4().hex[:8]}@example.com",
                        password_hash="test-password-hash",
                        auth_provider="email",
                        is_email_verified=True,
                    ),
                    UserRole(user_id=user_a_id, role="creator"),
                    UserRole(user_id=user_b_id, role="creator"),
                ]
            )

    fernet_key = Fernet.generate_key().decode("ascii")
    meta_settings = settings.model_copy(
        update={
            "meta_app_id": "test-meta-app-id",
            "meta_app_secret": "test-meta-app-secret",
            "meta_login_config_id": "test-meta-login-config",
            "meta_redirect_uri": "https://localhost:3000/api/v1/auth/instagram/callback",
            "token_encryption_key": fernet_key,
        }
    )
    observed_codes: list[str] = []

    def mock_meta(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth/access_token"):
            code = request.url.params.get("code", "")
            observed_codes.append(code)
            if code == "fail-token-exchange":
                return httpx.Response(
                    400,
                    json={
                        "error": {
                            "code": 190,
                            "message": "raw-provider-error-marker",
                        }
                    },
                )
            return httpx.Response(
                200,
                json={
                    "access_token": f"private-access-token-{code}",
                    "token_type": "bearer",
                    "expires_in": 3600,
                },
            )
        if request.url.path.endswith("/me"):
            if "fail-discovery" in request.url.params.get("access_token", ""):
                return httpx.Response(
                    403,
                    json={
                        "error": {
                            "code": 10,
                            "message": "raw-provider-error-marker",
                        }
                    },
                )
            return httpx.Response(200, json={"client_business_id": "test-business-id"})
        if "empty-accounts" in request.url.params.get("access_token", ""):
            return httpx.Response(200, json={"data": []})
        return httpx.Response(
            200,
            json={
                "data": [
                    {"id": "shared-instagram-id-1", "username": "shared_creator_one"},
                    {"id": "shared-instagram-id-2", "username": "shared_creator_two"},
                ]
            },
        )

    provider_http = httpx.AsyncClient(transport=httpx.MockTransport(mock_meta))
    app.dependency_overrides[get_settings] = lambda: meta_settings
    app.dependency_overrides[get_instagram_oauth_client] = lambda: InstagramUnifiedLoginClient(
        meta_settings,
        http_client=provider_http,
    )
    app.dependency_overrides[get_auth_rate_limiter] = lambda: AuthRateLimiter(
        store=auth_http_env["rate_store"],
        policies={
            "instagram_oauth_start": RateLimitPolicy(
                name="instagram_oauth_start",
                limit=30,
                window_seconds=900,
            ),
            "instagram_oauth_callback": RateLimitPolicy(
                name="instagram_oauth_callback",
                limit=50,
                window_seconds=900,
            ),
        },
    )

    csrf_token = f"csrf-{uuid.uuid4().hex}"
    state_store: InMemoryOAuthStateStore = auth_http_env["state_store"]

    def set_identity(user_id: uuid.UUID) -> dict[str, str]:
        client.cookies.set(
            meta_settings.access_cookie_name,
            create_access_token(user_id, "creator", meta_settings),
        )
        client.cookies.set(meta_settings.csrf_cookie_name, csrf_token)
        return {
            **ORIGIN_HEADER,
            meta_settings.csrf_header_name: csrf_token,
        }

    try:
        headers = set_identity(user_a_id)
        started = await client.post("/api/v1/auth/instagram/connect", headers=headers)
        assert started.status_code == 200, started.text
        authorization_url = started.json()["authorization_url"]
        state_a = parse_qs(urlsplit(authorization_url).query)["state"][0]
        assert "test-meta-app-secret" not in started.text

        tampered_state = state_a[:-1] + ("A" if state_a[-1] != "A" else "B")
        tampered = await client.get(
            "/api/v1/auth/instagram/callback",
            params={"state": tampered_state, "code": "tampered-code"},
        )
        assert tampered.status_code == 303
        tampered_location = tampered.headers["location"]
        assert parse_qs(urlsplit(tampered_location).query) == {
            "instagram": ["error"],
            "instagram_error": ["invalid_state"],
        }
        assert tampered_location.startswith("http://localhost:3000/reel-studio?")
        assert "tampered-code" not in tampered_location
        assert tampered.headers["cache-control"] == "no-store"
        assert tampered.headers["referrer-policy"] == "no-referrer"
        assert observed_codes == []

        headers_b = set_identity(user_b_id)
        owner_mismatch = await client.get(
            "/api/v1/auth/instagram/callback",
            params={"state": state_a, "code": "owner-mismatch-code"},
        )
        assert owner_mismatch.status_code == 303
        assert parse_qs(urlsplit(owner_mismatch.headers["location"]).query)[
            "instagram_error"
        ] == ["invalid_state"]
        assert "owner-mismatch-code" not in owner_mismatch.headers["location"]
        assert observed_codes == []

        set_identity(user_a_id)
        replayed = await client.get(
            "/api/v1/auth/instagram/callback",
            params={"state": state_a, "code": "replayed-code"},
        )
        assert replayed.status_code == 303
        assert parse_qs(urlsplit(replayed.headers["location"]).query)[
            "instagram_error"
        ] == ["invalid_state"]
        assert observed_codes == []

        expired_state = "expired-state-for-instagram-callback"
        await state_store.save_state(
            expired_state,
            OAuthStateBundle(
                mode="account_link",
                code_verifier=None,
                nonce=None,
                next_path="/reel-studio",
                expires_at_ts=0,
                owner_user_id=str(user_a_id),
            ),
            ttl_seconds=600,
            namespace="instagram",
        )
        expired_state_response = await client.get(
            "/api/v1/auth/instagram/callback",
            params={"state": expired_state, "code": "expired-state-code"},
        )
        assert expired_state_response.status_code == 303
        assert parse_qs(urlsplit(expired_state_response.headers["location"]).query)[
            "instagram_error"
        ] == ["invalid_state"]
        assert "expired-state-code" not in expired_state_response.headers["location"]
        assert observed_codes == []

        headers_a = set_identity(user_a_id)
        started_denied = await client.post("/api/v1/auth/instagram/connect", headers=headers_a)
        denied_state = parse_qs(urlsplit(started_denied.json()["authorization_url"]).query)[
            "state"
        ][0]
        denied = await client.get(
            "/api/v1/auth/instagram/callback",
            params={
                "state": denied_state,
                "error": "access_denied",
                "error_description": "raw-provider-error-marker",
            },
        )
        assert denied.status_code == 303
        denied_location = denied.headers["location"]
        assert parse_qs(urlsplit(denied_location).query) == {
            "instagram": ["denied"],
            "instagram_error": ["authorization_denied"],
        }
        assert "raw-provider-error-marker" not in denied_location
        assert "test-meta-app-secret" not in denied_location
        assert "private-access-token" not in denied_location
        assert "raw-provider-error-marker" not in caplog.text

        started_missing_code = await client.post(
            "/api/v1/auth/instagram/connect",
            headers=headers_a,
        )
        missing_code_state = parse_qs(
            urlsplit(started_missing_code.json()["authorization_url"]).query
        )["state"][0]
        missing_code = await client.get(
            "/api/v1/auth/instagram/callback",
            params={"state": missing_code_state},
        )
        assert missing_code.status_code == 303
        assert parse_qs(urlsplit(missing_code.headers["location"]).query)[
            "instagram_error"
        ] == ["missing_code"]
        assert "late-code" not in missing_code.headers["location"]
        replay_missing_code = await client.get(
            "/api/v1/auth/instagram/callback",
            params={"state": missing_code_state, "code": "late-code"},
        )
        assert parse_qs(urlsplit(replay_missing_code.headers["location"]).query)[
            "instagram_error"
        ] == ["invalid_state"]

        started_invalid_code = await client.post(
            "/api/v1/auth/instagram/connect",
            headers=headers_a,
        )
        invalid_code_state = parse_qs(
            urlsplit(started_invalid_code.json()["authorization_url"]).query
        )["state"][0]
        invalid_code = await client.get(
            "/api/v1/auth/instagram/callback",
            params=[
                ("state", invalid_code_state),
                ("code", "first-private-code"),
                ("code", "second-private-code"),
            ],
        )
        assert invalid_code.status_code == 303
        assert parse_qs(urlsplit(invalid_code.headers["location"]).query)[
            "instagram_error"
        ] == ["invalid_code"]
        assert "first-private-code" not in invalid_code.headers["location"]
        assert "second-private-code" not in invalid_code.headers["location"]

        for failing_code, expected_error in (
            ("fail-token-exchange", "authorization_expired"),
            ("fail-discovery", "permission_required"),
            ("empty-accounts", "no_accounts_available"),
        ):
            start_failure = await client.post(
                "/api/v1/auth/instagram/connect",
                headers=headers_a,
            )
            failure_state = parse_qs(
                urlsplit(start_failure.json()["authorization_url"]).query
            )["state"][0]
            failure = await client.get(
                "/api/v1/auth/instagram/callback",
                params={"state": failure_state, "code": failing_code},
            )
            assert failure.status_code == 303
            failure_location = failure.headers["location"]
            failure_params = parse_qs(urlsplit(failure_location).query)
            assert failure_params["instagram"] == ["error"]
            assert failure_params["instagram_error"] == [expected_error]
            for sensitive_value in (
                failing_code,
                "test-meta-app-secret",
                "private-access-token",
                "raw-provider-error-marker",
            ):
                assert sensitive_value not in failure_location
                assert sensitive_value not in caplog.text

        headers_a = set_identity(user_a_id)
        started_a = await client.post("/api/v1/auth/instagram/connect", headers=headers_a)
        state_a = parse_qs(urlsplit(started_a.json()["authorization_url"]).query)["state"][0]
        linked_a = await client.get(
            "/api/v1/auth/instagram/callback",
            params={"state": state_a, "code": "code-a"},
        )
        assert linked_a.status_code == 303
        assert linked_a.headers["location"].endswith("/reel-studio?instagram=connected")
        assert linked_a.headers["cache-control"] == "no-store"
        assert linked_a.headers["referrer-policy"] == "no-referrer"
        assert "code-a" not in linked_a.headers["location"]
        assert "test-meta-app-secret" not in linked_a.headers["location"]
        assert "private-access-token" not in linked_a.headers["location"]

        listed_a = await client.get("/api/v1/auth/instagram/accounts")
        assert listed_a.status_code == 200
        assert len(listed_a.json()) == 2
        assert {
            account["instagram_user_id"] for account in listed_a.json()
        } == {"shared-instagram-id-1", "shared-instagram-id-2"}
        assert "private-access-token" not in listed_a.text
        async with admin_maker() as db:
            connection = (
                await db.execute(
                    select(InstagramBusinessConnection).where(
                        InstagramBusinessConnection.owner_user_id == user_a_id
                    )
                )
            ).scalar_one()
            assert connection.expires_at is not None
            plaintext = TokenVaultService(meta_settings).decrypt_token(
                connection.encrypted_access_token,
                connection.encryption_key_version,
            )
            assert plaintext == "private-access-token-code-a"
            assert plaintext not in connection.encrypted_access_token

        async with admin_maker() as db:
            connection_for_expiry = (
                await db.execute(
                    select(InstagramBusinessConnection).where(
                        InstagramBusinessConnection.owner_user_id == user_a_id
                    )
                )
            ).scalar_one()
            connection_for_expiry.expires_at = datetime.now(UTC) - timedelta(seconds=1)
            await db.commit()
        expired_accounts = await client.get("/api/v1/auth/instagram/accounts")
        assert expired_accounts.status_code == 200
        assert {
            account["connection_status"] for account in expired_accounts.json()
        } == {"expired"}

        started_a_again = await client.post(
            "/api/v1/auth/instagram/connect",
            headers=headers_a,
        )
        state_a_again = parse_qs(
            urlsplit(started_a_again.json()["authorization_url"]).query
        )["state"][0]
        reconnected_a = await client.get(
            "/api/v1/auth/instagram/callback",
            params={"state": state_a_again, "code": "code-a2"},
        )
        assert reconnected_a.status_code == 303
        listed_a_again = await client.get("/api/v1/auth/instagram/accounts")
        assert len(listed_a_again.json()) == 2
        async with admin_maker() as db:
            connection = (
                await db.execute(
                    select(InstagramBusinessConnection).where(
                        InstagramBusinessConnection.owner_user_id == user_a_id
                    )
                )
            ).scalar_one()
            assert TokenVaultService(meta_settings).decrypt_token(
                connection.encrypted_access_token,
                connection.encryption_key_version,
            ) == "private-access-token-code-a2"

        headers_b = set_identity(user_b_id)
        started_b = await client.post("/api/v1/auth/instagram/connect", headers=headers_b)
        state_b = parse_qs(urlsplit(started_b.json()["authorization_url"]).query)["state"][0]
        conflict = await client.get(
            "/api/v1/auth/instagram/callback",
            params={"state": state_b, "code": "code-b"},
        )
        assert conflict.status_code == 303
        conflict_location = conflict.headers["location"]
        assert parse_qs(urlsplit(conflict_location).query)["instagram_error"] == [
            "account_conflict"
        ]
        assert "code-b" not in conflict_location
        assert "owner" not in conflict_location.lower()

        accounts_b = await client.get("/api/v1/auth/instagram/accounts")
        assert accounts_b.status_code == 200
        assert accounts_b.json() == []

        headers_a = set_identity(user_a_id)
        disconnected = await client.delete(
            "/api/v1/auth/instagram/accounts/shared-instagram-id-1",
            headers=headers_a,
        )
        assert disconnected.status_code == 204
        disconnected_accounts = await client.get("/api/v1/auth/instagram/accounts")
        assert {
            account["connection_status"] for account in disconnected_accounts.json()
        } == {"connected", "disconnected"}
        async with admin_maker() as db:
            assert (
                await db.execute(
                    select(InstagramBusinessConnection).where(
                        InstagramBusinessConnection.owner_user_id == user_a_id
                    )
                )
            ).scalar_one_or_none() is not None

        disconnected_last = await client.delete(
            "/api/v1/auth/instagram/accounts/shared-instagram-id-2",
            headers=headers_a,
        )
        assert disconnected_last.status_code == 204

        async with admin_maker() as db:
            remaining_connection = (
                await db.execute(
                    select(InstagramBusinessConnection).where(
                        InstagramBusinessConnection.owner_user_id == user_a_id
                    )
                )
            ).scalar_one_or_none()
            assert remaining_connection is None
            accounts = (
                await db.execute(
                    select(SocialAccount).where(SocialAccount.owner_user_id == user_a_id)
                )
            ).scalars().all()
            assert len(accounts) == 2
            assert all(account.business_connection_id is None for account in accounts)
            assert {account.connection_status for account in accounts} == {"disconnected"}
            assert (
                await db.execute(
                    select(OAuthToken)
                    .join(SocialAccount)
                    .where(SocialAccount.owner_user_id == user_a_id)
                )
            ).scalars().all() == []

        assert observed_codes == [
            "fail-token-exchange",
            "fail-discovery",
            "empty-accounts",
            "code-a",
            "code-a2",
            "code-b",
        ]
    finally:
        await provider_http.aclose()
    for sensitive_value in (
        "private-access-token",
        "test-meta-app-secret",
        "raw-provider-error-marker",
        "fail-token-exchange",
        "fail-discovery",
        "empty-accounts",
        "code-a",
        "code-a2",
        "code-b",
    ):
        assert sensitive_value not in caplog.text


async def test_full_http_email_auth_cookies_csrf_refresh_reuse_reset_and_rls_me(
    auth_http_env: dict[str, Any],
) -> None:
    client: AsyncClient = auth_http_env["client"]
    settings: Settings = auth_http_env["settings"]
    admin_maker: async_sessionmaker[AsyncSession] = auth_http_env["admin_maker"]
    email_sender: InMemoryEmailSender = auth_http_env["email_sender"]

    suffix = uuid.uuid4().hex[:8]
    email_a = f"http_creator_a_{suffix}@example.com"
    email_b = f"http_creator_b_{suffix}@example.com"
    pw_1 = "Http-Strong-Pass-1!"
    pw_2 = "Http-Rotated-Pass-2!"
    created_ids: list[uuid.UUID] = []

    try:
        # 0. OpenAPI exposes all 13 required platform auth endpoints
        openapi = await client.get("/openapi.json")
        assert openapi.status_code == 200
        paths = openapi.json()["paths"]
        for route_path in (
            "/api/v1/auth/signup",
            "/api/v1/auth/login",
            "/api/v1/auth/logout",
            "/api/v1/auth/logout-all",
            "/api/v1/auth/refresh",
            "/api/v1/auth/me",
            "/api/v1/auth/verify-email",
            "/api/v1/auth/resend-verification",
            "/api/v1/auth/forgot-password",
            "/api/v1/auth/reset-password",
            "/api/v1/auth/google/start",
            "/api/v1/auth/google/callback",
            "/api/v1/auth/link/google",
        ):
            assert route_path in paths

        # 1. Origin & schema role escalation rejections on /signup
        no_origin = await client.post(
            "/api/v1/auth/signup",
            json={"email": email_a, "password": pw_1},
        )
        assert no_origin.status_code == 403
        assert no_origin.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"

        evil_origin = await client.post(
            "/api/v1/auth/signup",
            headers={"Origin": "https://evil.example.com"},
            json={"email": email_a, "password": pw_1},
        )
        assert evil_origin.status_code == 403
        assert evil_origin.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"

        role_spoof = await client.post(
            "/api/v1/auth/signup",
            headers=ORIGIN_HEADER,
            json={"email": email_a, "password": pw_1, "role": "admin"},
        )
        assert role_spoof.status_code == 422

        # 2. Valid signup (does not claim external delivery when InMemoryEmailSender active)
        signup_res = await client.post(
            "/api/v1/auth/signup",
            headers=ORIGIN_HEADER,
            json={"email": email_a, "password": pw_1, "display_name": "Maya HTTP"},
        )
        assert signup_res.status_code == 201, signup_res.text
        signup_body = signup_res.json()
        user_a_id = uuid.UUID(signup_body["user_id"])
        created_ids.append(user_a_id)
        assert signup_body["email_verification_required"] is True
        assert signup_body["email_delivered_externally"] is False
        assert signup_body["delivery_status"] == "in_memory_captured"
        assert "access_token" not in signup_body and "refresh_token" not in signup_body
        verify_tok_1 = _extract_token_from_url(email_sender.sent_messages[-1].action_url)

        # Unverified login: wrong password -> 401 generic; correct password -> 403
        bad_pw_login = await client.post(
            "/api/v1/auth/login",
            headers=ORIGIN_HEADER,
            json={"email": email_a, "password": "WrongPassword!99"},
        )
        assert bad_pw_login.status_code == 401
        assert bad_pw_login.json()["error"]["code"] == "INVALID_CREDENTIALS"

        unver_login = await client.post(
            "/api/v1/auth/login",
            headers=ORIGIN_HEADER,
            json={"email": email_a, "password": pw_1},
        )
        assert unver_login.status_code == 403
        assert unver_login.json()["error"]["code"] == "EMAIL_VERIFICATION_REQUIRED"

        # 3. Resend verification anti-enumeration (identical output for existing vs missing)
        resend_exist = await client.post(
            "/api/v1/auth/resend-verification",
            headers=ORIGIN_HEADER,
            json={"email": email_a},
        )
        resend_miss = await client.post(
            "/api/v1/auth/resend-verification",
            headers=ORIGIN_HEADER,
            json={"email": f"missing-{suffix}@example.com"},
        )
        assert resend_exist.status_code == 202 and resend_miss.status_code == 202
        assert resend_exist.json() == resend_miss.json()
        assert resend_exist.json()["email_delivered_externally"] is False
        verify_tok_2 = _extract_token_from_url(email_sender.sent_messages[-1].action_url)

        # Older unused verification token is invalidated when resend issues a new one
        stale_ver = await client.post(
            "/api/v1/auth/verify-email",
            headers=ORIGIN_HEADER,
            json={"token": verify_tok_1},
        )
        assert stale_ver.status_code == 400

        verify_ok = await client.post(
            "/api/v1/auth/verify-email",
            headers=ORIGIN_HEADER,
            json={"token": verify_tok_2},
        )
        assert verify_ok.status_code == 200
        assert verify_ok.json()["verified"] is True

        # Replay fails closed
        verify_replay = await client.post(
            "/api/v1/auth/verify-email",
            headers=ORIGIN_HEADER,
            json={"token": verify_tok_2},
        )
        assert verify_replay.status_code == 400

        # 4. Login issues HttpOnly cookies and returns sanitized JSON (NO tokens in JSON)
        login_res = await client.post(
            "/api/v1/auth/login",
            headers=ORIGIN_HEADER,
            json={"email": email_a, "password": pw_1},
        )
        assert login_res.status_code == 200, login_res.text
        login_json = login_res.json()
        assert login_json["authenticated"] is True
        assert login_json["user"]["email"] == email_a
        assert login_json["user"]["role"] == "creator"
        assert "access_token" not in login_json and "refresh_token" not in login_json

        set_cookie_headers = login_res.headers.get_list("set-cookie")
        access_hdr = [
            h for h in set_cookie_headers if h.startswith(f"{settings.access_cookie_name}=")
        ]
        refresh_hdr = [
            h for h in set_cookie_headers if h.startswith(f"{settings.refresh_cookie_name}=")
        ]
        csrf_hdr = [h for h in set_cookie_headers if h.startswith(f"{settings.csrf_cookie_name}=")]
        assert access_hdr and "HttpOnly" in access_hdr[0] and "Path=/" in access_hdr[0]
        assert (
            refresh_hdr
            and "HttpOnly" in refresh_hdr[0]
            and f"Path={settings.api_v1_prefix}/auth" in refresh_hdr[0]
        )
        assert csrf_hdr and "HttpOnly" not in csrf_hdr[0]

        # Seed User A IG account + OAuthToken to confirm /me hides token & RLS isolates User B
        async with admin_maker() as ad_db:
            async with ad_db.begin():
                sa_a = SocialAccount(
                    owner_user_id=user_a_id,
                    platform="instagram",
                    ig_user_id=f"178490{suffix}",
                    username=f"maya_ig_{suffix}",
                    account_type="creator",
                    connection_status="connected",
                    granted_scopes=["instagram_business_basic"],
                )
                ad_db.add(sa_a)
                await ad_db.flush()
                ad_db.add(
                    OAuthToken(
                        social_account_id=sa_a.id,
                        encrypted_access_token="gAAAAAB_secret_ciphertext",
                        encryption_key_version="v1",
                        token_type="bearer",
                    )
                )

        # 5. GET /api/v1/auth/me works via HttpOnly cookie & exposes zero token material
        me_a = await client.get("/api/v1/auth/me")
        assert me_a.status_code == 200
        me_json = me_a.json()
        assert me_json["user"]["user_id"] == str(user_a_id)
        assert me_json["instagram_connection"]["ig_user_id"] == f"178490{suffix}"
        assert "encrypted_access_token" not in json.dumps(me_json)
        assert "gAAAAAB_secret_ciphertext" not in json.dumps(me_json)

        # Create User B and verify /me RLS isolation (User B sees None for User A's IG connection)
        b_signup = await client.post(
            "/api/v1/auth/signup",
            headers=ORIGIN_HEADER,
            json={"email": email_b, "password": pw_1},
        )
        user_b_id = uuid.UUID(b_signup.json()["user_id"])
        created_ids.append(user_b_id)
        b_ver_tok = _extract_token_from_url(email_sender.sent_messages[-1].action_url)
        await client.post(
            "/api/v1/auth/verify-email", headers=ORIGIN_HEADER, json={"token": b_ver_tok}
        )

        # Save User A cookies, log in as User B on a separate client or cookie jar
        async with AsyncClient(
            transport=ASGITransport(app=auth_http_env["app"], raise_app_exceptions=False),
            base_url="http://testserver",
        ) as client_b:
            b_login = await client_b.post(
                "/api/v1/auth/login",
                headers=ORIGIN_HEADER,
                json={"email": email_b, "password": pw_1},
            )
            assert b_login.status_code == 200
            me_b = await client_b.get("/api/v1/auth/me")
            assert me_b.status_code == 200
            assert me_b.json()["user"]["user_id"] == str(user_b_id)
            assert me_b.json()["instagram_connection"] is None

        # Unauthenticated /me rejected
        async with AsyncClient(
            transport=ASGITransport(app=auth_http_env["app"], raise_app_exceptions=False),
            base_url="http://testserver",
        ) as anon_client:
            assert (await anon_client.get("/api/v1/auth/me")).status_code == 401

        # 6. /refresh enforces CSRF & Origin, rotates token, and persists reuse family revocation
        no_csrf_refresh = await client.post("/api/v1/auth/refresh", headers=ORIGIN_HEADER)
        assert no_csrf_refresh.status_code == 403
        assert no_csrf_refresh.json()["error"]["code"] == "CSRF_TOKEN_INVALID"

        old_refresh = client.cookies.get(settings.refresh_cookie_name)
        csrf_val = client.cookies.get(settings.csrf_cookie_name)
        assert old_refresh and csrf_val

        refresh_ok = await client.post(
            "/api/v1/auth/refresh",
            headers={**ORIGIN_HEADER, settings.csrf_header_name: csrf_val},
        )
        assert refresh_ok.status_code == 200
        assert refresh_ok.json() == {"refreshed": True}
        new_refresh = client.cookies.get(settings.refresh_cookie_name)
        new_csrf = client.cookies.get(settings.csrf_cookie_name)
        assert new_refresh and new_refresh != old_refresh and new_csrf

        # Replay OLD refresh token -> 401 SESSION_REUSE_DETECTED & revokes entire family
        client.cookies.set(settings.refresh_cookie_name, old_refresh)
        replay_res = await client.post(
            "/api/v1/auth/refresh",
            headers={**ORIGIN_HEADER, settings.csrf_header_name: new_csrf},
        )
        assert replay_res.status_code == 401
        assert replay_res.json()["error"]["code"] == "SESSION_REUSE_DETECTED"

        # Now even NEW refresh token from that same compromised family MUST be rejected!
        client.cookies.set(settings.refresh_cookie_name, new_refresh)
        after_compromise = await client.post(
            "/api/v1/auth/refresh",
            headers={**ORIGIN_HEADER, settings.csrf_header_name: new_csrf},
        )
        assert after_compromise.status_code == 401
        assert after_compromise.json()["error"]["code"] == "SESSION_REUSE_DETECTED"

        # 7. Fresh login -> /logout revokes session (204) & preserves oauth_tokens;
        #    two sessions -> /logout-all revokes all & preserves oauth_tokens
        relogin_1 = await client.post(
            "/api/v1/auth/login",
            headers=ORIGIN_HEADER,
            json={"email": email_a, "password": pw_1},
        )
        assert relogin_1.status_code == 200
        csrf_1 = client.cookies.get(settings.csrf_cookie_name) or ""

        # Missing CSRF on logout fails 403
        assert (await client.post("/api/v1/auth/logout", headers=ORIGIN_HEADER)).status_code == 403

        logout_res = await client.post(
            "/api/v1/auth/logout",
            headers={**ORIGIN_HEADER, settings.csrf_header_name: csrf_1},
        )
        assert logout_res.status_code == 204
        assert not client.cookies.get(settings.access_cookie_name)

        # Multiple active sessions revoked via /logout-all while oauth_tokens remain intact
        await client.post(
            "/api/v1/auth/login", headers=ORIGIN_HEADER, json={"email": email_a, "password": pw_1}
        )
        await client.post(
            "/api/v1/auth/login", headers=ORIGIN_HEADER, json={"email": email_a, "password": pw_1}
        )
        csrf_2 = client.cookies.get(settings.csrf_cookie_name) or ""
        logout_all_res = await client.post(
            "/api/v1/auth/logout-all",
            headers={**ORIGIN_HEADER, settings.csrf_header_name: csrf_2},
        )
        assert logout_all_res.status_code == 204

        async with admin_maker() as ad_db:
            active_sess = (
                await ad_db.execute(
                    select(UserSession).where(
                        UserSession.user_id == user_a_id,
                        UserSession.revoked_at.is_(None),
                    )
                )
            ).scalars().all()
            assert active_sess == []
            tok_count = len(
                (
                    await ad_db.execute(
                        select(OAuthToken).where(
                            OAuthToken.social_account_id.in_(
                                select(SocialAccount.id).where(
                                    SocialAccount.owner_user_id == user_a_id
                                )
                            ),
                            OAuthToken.revoked_at.is_(None),
                        )
                    )
                ).scalars().all()
            )
            assert tok_count == 1

        # 8. Forgot password & reset password revoke active sessions and update Argon2id password
        await client.post(
            "/api/v1/auth/login", headers=ORIGIN_HEADER, json={"email": email_a, "password": pw_1}
        )
        fg_miss = await client.post(
            "/api/v1/auth/forgot-password",
            headers=ORIGIN_HEADER,
            json={"email": f"nonexistent-{suffix}@example.com"},
        )
        fg_hit = await client.post(
            "/api/v1/auth/forgot-password",
            headers=ORIGIN_HEADER,
            json={"email": email_a},
        )
        assert fg_miss.status_code == 202 and fg_hit.status_code == 202
        assert fg_miss.json() == fg_hit.json()
        reset_tok = _extract_token_from_url(email_sender.sent_messages[-1].action_url)

        reset_res = await client.post(
            "/api/v1/auth/reset-password",
            headers=ORIGIN_HEADER,
            json={"token": reset_tok, "new_password": pw_2},
        )
        assert reset_res.status_code == 200
        assert reset_res.json()["password_reset"] is True

        # Replay fails 400, old pw fails 401, new pw succeeds 200
        assert (
            await client.post(
                "/api/v1/auth/reset-password",
                headers=ORIGIN_HEADER,
                json={"token": reset_tok, "new_password": "ThirdPass!99"},
            )
        ).status_code == 400
        assert (
            await client.post(
                "/api/v1/auth/login",
                headers=ORIGIN_HEADER,
                json={"email": email_a, "password": pw_1},
            )
        ).status_code == 401
        assert (
            await client.post(
                "/api/v1/auth/login",
                headers=ORIGIN_HEADER,
                json={"email": email_a, "password": pw_2},
            )
        ).status_code == 200
    finally:
        async with admin_maker() as ad_db:
            async with ad_db.begin():
                for uid in created_ids:
                    usr = await ad_db.get(User, uid)
                    if usr is not None:
                        await ad_db.delete(usr)


async def test_google_http_start_callback_collision_linking_and_rate_limit(
    auth_http_env: dict[str, Any],
) -> None:
    settings: Settings = auth_http_env["settings"]
    admin_maker: async_sessionmaker[AsyncSession] = auth_http_env["admin_maker"]
    runtime_maker: async_sessionmaker[AsyncSession] = auth_http_env["runtime_maker"]
    email_sender: InMemoryEmailSender = auth_http_env["email_sender"]
    private_pem: bytes = auth_http_env["private_pem"]
    jwks: dict[str, Any] = auth_http_env["jwks"]
    code_map: dict[str, str] = auth_http_env["code_map"]

    # Harden cookies with cookie_secure=True and tight login rate limit on dedicated test app
    secure_settings = settings.model_copy(update={"cookie_secure": True})
    tight_policies = {
        "signup": RateLimitPolicy(name="signup", limit=10, window_seconds=900),
        "login": RateLimitPolicy(name="login", limit=2, window_seconds=900),
        "forgot_password": RateLimitPolicy(name="forgot_password", limit=10, window_seconds=900),
        "resend_verification": RateLimitPolicy(
            name="resend_verification", limit=10, window_seconds=900
        ),
        "reset_password": RateLimitPolicy(name="reset_password", limit=10, window_seconds=900),
        "google_callback": RateLimitPolicy(name="google_callback", limit=20, window_seconds=900),
        "google_link": RateLimitPolicy(name="google_link", limit=5, window_seconds=900),
        "refresh": RateLimitPolicy(name="refresh", limit=10, window_seconds=300),
    }
    state_store = InMemoryOAuthStateStore()
    rate_store = InMemoryRateLimitStore()
    app = _make_mock_app(
        runtime_maker=runtime_maker,
        settings=secure_settings,
        email_sender=email_sender,
        state_store=state_store,
        rate_store=rate_store,
        rate_policies=tight_policies,
        jwks=jwks,
        code_to_id_token=code_map,
    )

    suffix = uuid.uuid4().hex[:8]
    fresh_google_email = f"http-google-fresh-{suffix}@gmail.com"
    verified_email = f"http-google-ver-{suffix}@gmail.com"
    unverified_email = f"http-google-unver-{suffix}@gmail.com"
    user_pw = "Google-Http-Link-Pass-99!"
    cleanup_ids: list[uuid.UUID] = []

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app, raise_app_exceptions=False),
            base_url="https://testserver",
        ) as client:
            # 1. Start + fresh Google callback (sanitizes //evil.com next, emits Secure cookies)
            start_1 = await client.get("/api/v1/auth/google/start?next=//evil.com")
            assert start_1.status_code == 302
            auth_qs = parse_qs(urlsplit(start_1.headers["location"]).query)
            state_1 = auth_qs["state"][0]
            nonce_1 = auth_qs["nonce"][0]
            assert auth_qs["code_challenge_method"] == ["S256"]

            code_map["g_code_fresh"] = _sign_google_id_token(
                private_pem=private_pem,
                kid="google-test-kid-1",
                aud="cm-google-client-id",
                iss="https://accounts.google.com",
                sub=f"http-gsub-fresh-{suffix}",
                email=fresh_google_email,
                email_verified=True,
                nonce=nonce_1,
            )

            # Missing/tampered OAuth state cookie/param rejected 401
            bad_state = await client.get(
                f"/api/v1/auth/google/callback?state=tampered-{state_1}&code=g_code_fresh"
            )
            assert bad_state.status_code == 401
            assert bad_state.json()["error"]["code"] == "OAUTH_STATE_INVALID"

            cb_fresh = await client.get(
                f"/api/v1/auth/google/callback?state={state_1}&code=g_code_fresh"
            )
            assert cb_fresh.status_code == 302
            assert cb_fresh.headers["location"] == "http://localhost:3000/dashboard"

            # Verify Secure cookie attribute is emitted when cookie_secure=True
            cookie_hdrs = cb_fresh.headers.get_list("set-cookie")
            acc_hdrs = [
                h for h in cookie_hdrs if h.startswith(f"{secure_settings.access_cookie_name}=")
            ]
            assert acc_hdrs and "Secure" in acc_hdrs[0] and "HttpOnly" in acc_hdrs[0]

            # State replay fails closed 401 OAUTH_STATE_INVALID
            replay_cb = await client.get(
                f"/api/v1/auth/google/callback?state={state_1}&code=g_code_fresh"
            )
            assert replay_cb.status_code == 401
            assert replay_cb.json()["error"]["code"] == "OAUTH_STATE_INVALID"

            async with admin_maker() as ad_db:
                fresh_user = (
                    await ad_db.execute(select(User).where(User.email == fresh_google_email))
                ).scalar_one()
                cleanup_ids.append(fresh_user.id)

            # 2. Seed unverified and verified email accounts to test SEC-02 collisions
            s_unver = await client.post(
                "/api/v1/auth/signup",
                headers=ORIGIN_HEADER,
                json={"email": unverified_email, "password": user_pw},
            )
            cleanup_ids.append(uuid.UUID(s_unver.json()["user_id"]))

            s_ver = await client.post(
                "/api/v1/auth/signup",
                headers=ORIGIN_HEADER,
                json={"email": verified_email, "password": user_pw},
            )
            ver_uid = uuid.UUID(s_ver.json()["user_id"])
            cleanup_ids.append(ver_uid)
            ver_tok = _extract_token_from_url(email_sender.sent_messages[-1].action_url)
            await client.post(
                "/api/v1/auth/verify-email", headers=ORIGIN_HEADER, json={"token": ver_tok}
            )

            # 2a. Collision on unverified account redirects with NO session cookies
            client.cookies.clear()
            start_2 = await client.get("/api/v1/auth/google/start")
            qs_2 = parse_qs(urlsplit(start_2.headers["location"]).query)
            code_map["g_code_unver"] = _sign_google_id_token(
                private_pem=private_pem,
                kid="google-test-kid-1",
                aud="cm-google-client-id",
                iss="https://accounts.google.com",
                sub=f"http-gsub-unver-{suffix}",
                email=unverified_email,
                email_verified=True,
                nonce=qs_2["nonce"][0],
            )
            cb_unver = await client.get(
                f"/api/v1/auth/google/callback?state={qs_2['state'][0]}&code=g_code_unver"
            )
            assert cb_unver.status_code == 302
            assert (
                cb_unver.headers["location"]
                == "http://localhost:3000/login?error=email_verification_required"
            )
            assert secure_settings.access_cookie_name not in client.cookies

            # 2b. Collision on verified account -> link_required, NO merge, NO session cookies
            start_3 = await client.get("/api/v1/auth/google/start")
            qs_3 = parse_qs(urlsplit(start_3.headers["location"]).query)
            ver_id_tok = _sign_google_id_token(
                private_pem=private_pem,
                kid="google-test-kid-1",
                aud="cm-google-client-id",
                iss="https://accounts.google.com",
                sub=f"http-gsub-ver-{suffix}",
                email=verified_email,
                email_verified=True,
                nonce=qs_3["nonce"][0],
            )
            code_map["g_code_ver"] = ver_id_tok
            cb_ver = await client.get(
                f"/api/v1/auth/google/callback?state={qs_3['state'][0]}&code=g_code_ver"
            )
            assert cb_ver.status_code == 302
            assert cb_ver.headers["location"] == "http://localhost:3000/login?error=link_required"
            assert secure_settings.access_cookie_name not in client.cookies

            # 3. Logged-in user enforces CSRF & re-auth before POST /auth/link/google
            login_ver = await client.post(
                "/api/v1/auth/login",
                headers=ORIGIN_HEADER,
                json={"email": verified_email, "password": user_pw},
            )
            assert login_ver.status_code == 200
            csrf_ver = client.cookies.get(secure_settings.csrf_cookie_name) or ""

            # CSRF required
            assert (
                await client.post(
                    "/api/v1/auth/link/google",
                    headers=ORIGIN_HEADER,
                    json={"id_token": ver_id_tok, "current_password": user_pw},
                )
            ).status_code == 403

            # Wrong current password rejected 401
            bad_reauth = await client.post(
                "/api/v1/auth/link/google",
                headers={**ORIGIN_HEADER, secure_settings.csrf_header_name: csrf_ver},
                json={"id_token": ver_id_tok, "current_password": "Wrong-Password!"},
            )
            assert bad_reauth.status_code == 401

            # Explicit link succeeds
            link_ok = await client.post(
                "/api/v1/auth/link/google",
                headers={**ORIGIN_HEADER, secure_settings.csrf_header_name: csrf_ver},
                json={"id_token": ver_id_tok, "current_password": user_pw},
            )
            assert link_ok.status_code == 200
            assert link_ok.json()["linked"] is True

            # Subsequent Google login authenticates the explicitly linked user
            start_4 = await client.get("/api/v1/auth/google/start?next=/analytics")
            qs_4 = parse_qs(urlsplit(start_4.headers["location"]).query)
            code_map["g_code_ver_2"] = _sign_google_id_token(
                private_pem=private_pem,
                kid="google-test-kid-1",
                aud="cm-google-client-id",
                iss="https://accounts.google.com",
                sub=f"http-gsub-ver-{suffix}",
                email=verified_email,
                email_verified=True,
                nonce=qs_4["nonce"][0],
            )
            cb_linked = await client.get(
                f"/api/v1/auth/google/callback?state={qs_4['state'][0]}&code=g_code_ver_2"
            )
            assert cb_linked.status_code == 302
            assert cb_linked.headers["location"] == "http://localhost:3000/analytics"

            # 4. Login sliding-window rate limit returns 429 RATE_LIMITED
            rl_email = f"ratelimit-{suffix}@example.com"
            await client.post(
                "/api/v1/auth/login",
                headers=ORIGIN_HEADER,
                json={"email": rl_email, "password": "Bad"},
            )
            await client.post(
                "/api/v1/auth/login",
                headers=ORIGIN_HEADER,
                json={"email": rl_email, "password": "Bad"},
            )
            rl_blocked = await client.post(
                "/api/v1/auth/login",
                headers=ORIGIN_HEADER,
                json={"email": rl_email, "password": "Bad"},
            )
            assert rl_blocked.status_code == 429
            assert rl_blocked.json()["error"]["code"] == "RATE_LIMITED"
            assert rl_blocked.json()["error"]["details"]["retry_after_seconds"] >= 1
    finally:
        async with admin_maker() as ad_db:
            async with ad_db.begin():
                for uid in cleanup_ids:
                    usr = await ad_db.get(User, uid)
                    if usr is not None:
                        await ad_db.delete(usr)
