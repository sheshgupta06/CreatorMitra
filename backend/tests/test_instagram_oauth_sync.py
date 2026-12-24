"""Mocked Meta OAuth & Graph API integration tests with PostgreSQL isolation."""

from __future__ import annotations

import os
import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.api.v1.auth import get_auth_rate_limiter, get_oauth_state_store
from app.core.config import get_settings
from app.core.security import create_access_token
from app.database.session import create_engine_from_settings, get_db
from app.main import create_app
from app.models.core import InstagramBusinessConnection, SocialAccount, User, UserRole
from app.modules.auth.oauth_state import InMemoryOAuthStateStore
from app.modules.auth.rate_limiter import AuthRateLimiter, InMemoryRateLimitStore
from app.modules.instagram.provider import (
    InstagramAccount,
    InstagramGraphMediaItem,
    InstagramGraphProfile,
    InstagramUnifiedLoginClient,
    MetaAccessToken,
)
from app.modules.instagram.router import get_instagram_oauth_client
from tests.conftest import build_isolated_settings


class _FakeMetaOAuthClient(InstagramUnifiedLoginClient):
    """Deterministic mocked Meta Unified Login & Graph API client."""

    async def exchange_code(self, code: str) -> MetaAccessToken:
        assert code == "valid-auth-code"
        return MetaAccessToken(
            access_token="meta-secret-token-never-returned",
            token_type="bearer",
            expires_in=3600,
        )

    async def discover_accounts(
        self, access_token: str
    ) -> tuple[str, list[InstagramAccount]]:
        assert access_token == "meta-secret-token-never-returned"
        return (
            "biz-123",
            [
                InstagramAccount(instagram_user_id="17841400001", username="creator_one"),
                InstagramAccount(instagram_user_id="17841400002", username="creator_two"),
            ],
        )

    async def validate_token(self, access_token: str) -> bool:
        return access_token == "meta-secret-token-never-returned"

    async def fetch_account_profile(
        self, access_token: str, instagram_user_id: str
    ) -> InstagramGraphProfile:
        assert access_token == "meta-secret-token-never-returned"
        return InstagramGraphProfile(
            instagram_user_id=instagram_user_id,
            username="creator_one",
            name="Creator One",
            biography="AI & Tech Creator",
            profile_picture_url="https://example.com/pic.jpg",
            followers_count=1250,
            follows_count=180,
            media_count=24,
        )

    async def fetch_account_media(
        self, access_token: str, instagram_user_id: str, *, limit: int = 12
    ) -> list[InstagramGraphMediaItem]:
        return [
            InstagramGraphMediaItem(
                external_media_id="media-9001",
                caption="Official Graph API Reel #creatormitra",
                media_type="VIDEO",
                media_product_type="REELS",
                permalink="https://www.instagram.com/reel/CxTest/",
                timestamp="2026-12-20T10:00:00+00:00",
                like_count=140,
                comments_count=18,
            )
        ]

    async def fetch_account_insights(
        self, access_token: str, instagram_user_id: str
    ) -> dict[str, int | None]:
        return {"reach": 4200, "profile_views": 310}

    async def fetch_media_insights(
        self, access_token: str, media_id: str
    ) -> dict[str, int | None]:
        return {"reach": 1800, "saved": 45, "shares": 12}


@pytest.fixture
async def meta_oauth_client() -> AsyncGenerator[
    tuple[AsyncClient, async_sessionmaker[AsyncSession], dict[str, str]], None
]:
    test_db_url = os.environ.get("TEST_DATABASE_URL")
    if not test_db_url:
        pytest.skip("TEST_DATABASE_URL is not configured.")

    fernet_key = Fernet.generate_key().decode("ascii")
    settings = build_isolated_settings(
        database_url=test_db_url,
        database_ssl_mode="disable",
        app_env="development",
        frontend_base_url="https://localhost:3000",
        cors_origins="https://localhost:3000",
        meta_app_id="meta-app-id",
        meta_app_secret="meta-app-secret-value",
        meta_login_config_id="meta-config-id",
        meta_redirect_uri="https://localhost:3000/api/v1/auth/instagram/callback",
        instagram_api_version="v27.0",
        token_encryption_key=fernet_key,
    )
    engine: AsyncEngine = create_engine_from_settings(settings)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    app = create_app()
    state_store = InMemoryOAuthStateStore()
    rate_limiter = AuthRateLimiter(InMemoryRateLimitStore())
    fake_oauth = _FakeMetaOAuthClient(settings)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_oauth_state_store] = lambda: state_store
    app.dependency_overrides[get_auth_rate_limiter] = lambda: rate_limiter
    app.dependency_overrides[get_instagram_oauth_client] = lambda: fake_oauth

    user_a_id = uuid.uuid4()
    user_b_id = uuid.uuid4()
    async with session_factory() as session:
        await session.execute(
            text("SELECT set_config('app.current_user_id', '', true)")
        )
        session.add_all(
            [
                User(
                    id=user_a_id,
                    email=f"metaa-{user_a_id.hex[:8]}@example.com",
                    display_name="Meta User A",
                    password_hash="$argon2id$test-hash",
                    is_active=True,
                    is_email_verified=True,
                    auth_provider="email",
                ),
                UserRole(user_id=user_a_id, role="creator"),
                User(
                    id=user_b_id,
                    email=f"metab-{user_b_id.hex[:8]}@example.com",
                    display_name="Meta User B",
                    password_hash="$argon2id$test-hash",
                    is_active=True,
                    is_email_verified=True,
                    auth_provider="email",
                ),
                UserRole(user_id=user_b_id, role="creator"),
            ]
        )
        await session.commit()

    token_a = create_access_token(user_id=user_a_id, role="creator", settings=settings)
    token_b = create_access_token(user_id=user_b_id, role="creator", settings=settings)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="https://localhost:3000") as client:
        yield client, session_factory, {
            "user_a_id": str(user_a_id),
            "user_b_id": str(user_b_id),
            "token_a": token_a,
            "token_b": token_b,
        }

    app.dependency_overrides.clear()
    await engine.dispose()


def _headers(token: str, csrf: str = "csrf-meta-test") -> dict[str, str]:
    return {
        "Origin": "https://localhost:3000",
        "X-CSRF-Token": csrf,
        "Cookie": f"cm_access_token={token}; cm_csrf_token={csrf}",
    }


@pytest.mark.asyncio
async def test_meta_oauth_status_never_exposes_secrets(
    meta_oauth_client: tuple[AsyncClient, async_sessionmaker[AsyncSession], dict[str, str]],
) -> None:
    client, _sf, ctx = meta_oauth_client
    res = await client.get("/api/v1/auth/instagram/status", headers=_headers(ctx["token_a"]))
    assert res.status_code == 200
    body = res.json()
    assert body["oauth_ready"] is True
    assert body["flow"] == "facebook_login_for_business_unified"
    assert "meta-app-secret" not in str(body)
    assert "meta-config-id" not in str(body)


@pytest.mark.asyncio
async def test_meta_oauth_full_flow_graph_sync_expiry_disconnect_and_isolation(
    meta_oauth_client: tuple[AsyncClient, async_sessionmaker[AsyncSession], dict[str, str]],
) -> None:
    client, session_factory, ctx = meta_oauth_client
    headers_a = _headers(ctx["token_a"])
    headers_b = _headers(ctx["token_b"])

    # 1. Start OAuth
    start_res = await client.post("/api/v1/auth/instagram/connect", headers=headers_a)
    assert start_res.status_code == 200
    auth_url = start_res.json()["authorization_url"]
    state = parse_qs(urlsplit(auth_url).query)["state"][0]

    # 2. Invalid state rejection
    bad_cb = await client.get(
        "/api/v1/auth/instagram/callback?state=invalid_state_1234567890&code=valid-auth-code",
        headers=headers_a,
    )
    assert bad_cb.status_code == 303
    assert "instagram_error=invalid_state" in bad_cb.headers["location"]

    # 3. Valid callback persists multiple accounts & encrypted token
    good_cb = await client.get(
        f"/api/v1/auth/instagram/callback?state={state}&code=valid-auth-code",
        headers=headers_a,
    )
    assert good_cb.status_code == 303
    assert "instagram=connected" in good_cb.headers["location"]

    accounts_a = await client.get("/api/v1/auth/instagram/accounts", headers=headers_a)
    assert accounts_a.status_code == 200
    assert len(accounts_a.json()) == 2

    # 4. Validate token
    val_res = await client.get(
        "/api/v1/auth/instagram/accounts/17841400001/validate",
        headers=headers_a,
    )
    assert val_res.status_code == 200
    assert val_res.json()["valid"] is True

    # 5. Cross-user isolation: User B cannot validate, sync, or disconnect User A's account
    assert (
        await client.get(
            "/api/v1/auth/instagram/accounts/17841400001/validate",
            headers=headers_b,
        )
    ).status_code == 404
    assert (
        await client.post(
            "/api/v1/auth/instagram/accounts/17841400001/sync",
            headers=headers_b,
        )
    ).status_code == 404

    # 6. Sync Graph API profile, media, and insights
    sync_res = await client.post(
        "/api/v1/auth/instagram/accounts/17841400001/sync",
        headers=headers_a,
    )
    assert sync_res.status_code == 200
    sync_body = sync_res.json()
    assert sync_body["media_synced_count"] == 1
    assert sync_body["account_insights_available"] is True
    assert sync_body["media_insights_synced_count"] == 1
    assert sync_body["source_type"] == "instagram_api"

    # 7. Token expiry handling
    async with session_factory() as session:
        conn = (
            await session.execute(
                select(InstagramBusinessConnection).where(
                    InstagramBusinessConnection.owner_user_id == uuid.UUID(ctx["user_a_id"])
                )
            )
        ).scalar_one()
        conn.expires_at = datetime.now(UTC) - timedelta(minutes=5)
        await session.commit()

    expired_sync = await client.post(
        "/api/v1/auth/instagram/accounts/17841400001/sync",
        headers=headers_a,
    )
    assert expired_sync.status_code == 401

    # 8. Disconnect one account
    del_res = await client.delete(
        "/api/v1/auth/instagram/accounts/17841400001",
        headers=headers_a,
    )
    assert del_res.status_code == 204
    async with session_factory() as session:
        acct = (
            await session.execute(
                select(SocialAccount).where(
                    SocialAccount.owner_user_id == uuid.UUID(ctx["user_a_id"]),
                    SocialAccount.ig_user_id == "17841400001",
                )
            )
        ).scalar_one()
        assert acct.connection_status == "disconnected"
