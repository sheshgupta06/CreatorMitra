"""Integration & cross-user isolation tests for Calendar, Discovery, Analyzer, and MCP."""

import os
import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.security import create_access_token
from app.database.session import create_engine_from_settings, get_db
from app.main import create_app
from app.models.core import User, UserRole
from app.modules.creators.models import CreatorProfile
from app.modules.creators.repository import CreatorRepository
from app.modules.media.models import CreatorMedia
from tests.conftest import build_isolated_settings


@pytest.fixture
async def modules_client() -> AsyncGenerator[
    tuple[AsyncClient, async_sessionmaker[AsyncSession], dict[str, str]], None
]:
    test_db_url = os.environ.get("TEST_DATABASE_URL")
    if not test_db_url:
        pytest.skip("TEST_DATABASE_URL is not configured.")

    settings = build_isolated_settings(
        database_url=test_db_url,
        database_ssl_mode="disable",
        app_env="development",
    )
    engine: AsyncEngine = create_engine_from_settings(settings)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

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
                    email=f"usera-{user_a_id.hex[:8]}@example.com",
                    display_name="User A",
                    password_hash="$argon2id$test-hash",
                    is_active=True,
                    is_email_verified=True,
                    auth_provider="email",
                ),
                UserRole(user_id=user_a_id, role="creator"),
                User(
                    id=user_b_id,
                    email=f"userb-{user_b_id.hex[:8]}@example.com",
                    display_name="User B",
                    password_hash="$argon2id$test-hash",
                    is_active=True,
                    is_email_verified=True,
                    auth_provider="email",
                ),
                UserRole(user_id=user_b_id, role="creator"),
            ]
        )
        await session.commit()

    token_a = create_access_token(
        user_id=user_a_id,
        role="creator",
        settings=settings,
    )
    token_b = create_access_token(
        user_id=user_b_id,
        role="creator",
        settings=settings,
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://localhost:3000") as client:
        yield client, session_factory, {
            "user_a_id": str(user_a_id),
            "user_b_id": str(user_b_id),
            "token_a": token_a,
            "token_b": token_b,
        }

    app.dependency_overrides.clear()
    await engine.dispose()


def _auth_headers(token: str, csrf: str = "csrf-test-token") -> dict[str, str]:
    return {
        "Origin": "http://localhost:3000",
        "X-CSRF-Token": csrf,
        "Cookie": f"cm_access_token={token}; cm_csrf_token={csrf}",
    }


@pytest.mark.asyncio
async def test_calendar_persistence_and_cross_user_isolation(
    modules_client: tuple[AsyncClient, async_sessionmaker[AsyncSession], dict[str, str]],
) -> None:
    client, _sf, ctx = modules_client
    headers_a = _auth_headers(ctx["token_a"])
    headers_b = _auth_headers(ctx["token_b"])

    create_res = await client.post(
        "/api/v1/calendar/entries",
        headers=headers_a,
        json={
            "title": "User A Reel Plan",
            "content_type": "REEL",
            "status": "scheduled",
            "scheduled_date": "2026-12-25",
            "scheduled_time": "18:00:00",
        },
    )
    assert create_res.status_code == 201
    entry_id = create_res.json()["id"]

    # User A sees their entry
    list_a = await client.get("/api/v1/calendar/entries", headers=headers_a)
    assert list_a.status_code == 200
    assert any(item["id"] == entry_id for item in list_a.json()["items"])

    # User B cannot see, update, or delete User A's entry
    list_b = await client.get("/api/v1/calendar/entries", headers=headers_b)
    assert list_b.status_code == 200
    assert all(item["id"] != entry_id for item in list_b.json()["items"])

    patch_b = await client.patch(
        f"/api/v1/calendar/entries/{entry_id}",
        headers=headers_b,
        json={"title": "Hijacked"},
    )
    assert patch_b.status_code == 404

    del_b = await client.delete(
        f"/api/v1/calendar/entries/{entry_id}",
        headers=headers_b,
    )
    assert del_b.status_code == 404


@pytest.mark.asyncio
async def test_discovery_isolation_and_content_analyzer_null_preservation(
    modules_client: tuple[AsyncClient, async_sessionmaker[AsyncSession], dict[str, str]],
) -> None:
    client, session_factory, ctx = modules_client
    headers_a = _auth_headers(ctx["token_a"])
    headers_b = _auth_headers(ctx["token_b"])

    user_a_id = uuid.UUID(ctx["user_a_id"])
    profile_id = uuid.uuid4()
    media_id = uuid.uuid4()

    async with session_factory() as session:
        data_source = await CreatorRepository(session).get_or_create_hikerapi_data_source()
        source_id = data_source.id
        session.add(
            CreatorProfile(
                id=profile_id,
                owner_user_id=user_a_id,
                username=f"creator_{profile_id.hex[:8]}",
                display_name="Real Creator A",
                followers_count=1200,
                following_count=210,
                media_count=12,
                detected_niche="Tech & AI",
                source_type="public_research",
                source_id=source_id,
                collected_at=datetime.now(UTC),
                license_reference="public_research",
                data_freshness="fresh",
            )
        )
        session.add(
            CreatorMedia(
                id=media_id,
                owner_user_id=user_a_id,
                creator_profile_id=profile_id,
                dedup_key=f"dedup-{media_id.hex}",
                media_type="VIDEO",
                media_product_type="REELS",
                caption="5 Free AI Tools for Students #aitools #productivity",
                hashtags=["aitools", "productivity"],
                published_at=datetime.now(UTC),
                source_type="public_research",
                source_id=source_id,
                collected_at=datetime.now(UTC),
                license_reference="public_research",
                data_freshness="fresh",
            )
        )
        await session.commit()

    # Discovery search is isolated to owner
    search_a = await client.get("/api/v1/discovery/search", headers=headers_a)
    assert search_a.status_code == 200
    assert search_a.json()["total"] == 1
    assert search_a.json()["broad_search_supported"] is False

    search_b = await client.get("/api/v1/discovery/search", headers=headers_b)
    assert search_b.status_code == 200
    assert search_b.json()["total"] == 0

    # Save & cross-user delete protection
    save_a = await client.post(
        "/api/v1/discovery/saved",
        headers=headers_a,
        json={
            "creator_profile_id": str(profile_id),
            "username": f"creator_{profile_id.hex[:8]}",
            "followers_count": 1200,
        },
    )
    assert save_a.status_code == 201
    saved_id = save_a.json()["id"]

    del_b = await client.delete(
        f"/api/v1/discovery/saved/{saved_id}",
        headers=headers_b,
    )
    assert del_b.status_code == 404

    # Content Analyzer preserves NULL metrics and enforces owner scope
    analyze_a = await client.post(
        "/api/v1/intelligence/analyze-content",
        headers=headers_a,
        json={"media_id": str(media_id)},
    )
    assert analyze_a.status_code == 200
    body = analyze_a.json()
    assert body["metrics"]["views"] is None
    assert body["metrics"]["likes"] is None
    assert body["is_ai_generated_summary"] is True

    analyze_b = await client.post(
        "/api/v1/intelligence/analyze-content",
        headers=headers_b,
        json={"media_id": str(media_id)},
    )
    assert analyze_b.status_code == 404


@pytest.mark.asyncio
async def test_mcp_endpoints_return_real_tools_and_status(
    modules_client: tuple[AsyncClient, async_sessionmaker[AsyncSession], dict[str, str]],
) -> None:
    client, _sf, ctx = modules_client
    headers_a = _auth_headers(ctx["token_a"])

    status_res = await client.get("/api/v1/mcp/status", headers=headers_a)
    assert status_res.status_code == 200
    assert status_res.json()["registered_tools_count"] == 7

    tools_res = await client.get("/api/v1/mcp/tools", headers=headers_a)
    assert tools_res.status_code == 200
    assert tools_res.json()["total"] == 7


@pytest.mark.asyncio
async def test_hikerapi_sync_content_persists_media_and_enforces_isolation(
    modules_client: tuple[AsyncClient, async_sessionmaker[AsyncSession], dict[str, str]],
) -> None:
    client, session_factory, ctx = modules_client
    headers_a = _auth_headers(ctx["token_a"])
    headers_b = _auth_headers(ctx["token_b"])

    from app.modules.hikerapi.router import get_hikerapi_service
    from app.modules.hikerapi.schemas import HikerAPIPublicProfile

    user_a_id = uuid.UUID(ctx["user_a_id"])
    profile_id = uuid.uuid4()

    async with session_factory() as session:
        data_source = await CreatorRepository(session).get_or_create_hikerapi_data_source()
        session.add(
            CreatorProfile(
                id=profile_id,
                owner_user_id=user_a_id,
                username=f"sync_{profile_id.hex[:8]}",
                display_name="Sync Creator",
                followers_count=500,
                following_count=100,
                media_count=1,
                source_type="public_research",
                source_id=data_source.id,
                collected_at=datetime.now(UTC),
                license_reference=data_source.license_reference,
                data_freshness="hikerapi_public_snapshot",
            )
        )
        await session.commit()

    class _FakeProvider:
        async def get_user_medias(self, _user_id: str) -> list[dict[str, object]]:
            return [
                {
                    "pk": "99887766",
                    "code": "Cz8xYkTest",
                    "media_type": 2,
                    "product_type": "clips",
                    "caption_text": "AI workflow demo #aitools #creatormitra",
                    "like_count": 42,
                    "comment_count": 5,
                    "play_count": 320,
                    "video_duration": 24.0,
                    "taken_at": 1766200000,
                }
            ]

    class _FakeService:
        _provider = _FakeProvider()

        async def lookup_public_profile(self, username: str) -> HikerAPIPublicProfile:
            return HikerAPIPublicProfile(pk="123456789", username=username)

    transport = client._transport  # type: ignore[attr-defined]
    app = transport.app  # type: ignore[attr-defined]
    app.dependency_overrides[get_hikerapi_service] = lambda: _FakeService()
    try:
        # User B cannot sync User A's profile
        sync_b = await client.post(
            f"/api/v1/hikerapi/connections/{profile_id}/sync-content",
            headers=headers_b,
        )
        assert sync_b.status_code == 404

        # User A syncs public media
        sync_a = await client.post(
            f"/api/v1/hikerapi/connections/{profile_id}/sync-content",
            headers=headers_a,
        )
        assert sync_a.status_code == 200
        assert sync_a.json()["synced_count"] == 1

        # Verify persisted media & NULL private metrics
        media_res = await client.get(
            f"/api/v1/creators/{profile_id}/media",
            headers=headers_a,
        )
        assert media_res.status_code == 200
        items = media_res.json()["items"]
        assert len(items) == 1
        assert items[0]["metrics"]["likes"] == 42
        assert items[0]["metrics"]["comments"] == 5
        assert items[0]["metrics"]["views"] == 320
        assert items[0]["metrics"]["reach"] is None
        assert items[0]["metrics"]["saves"] is None
    finally:
        app.dependency_overrides.pop(get_hikerapi_service, None)

