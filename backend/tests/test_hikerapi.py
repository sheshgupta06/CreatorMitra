"""Unit and authenticated API tests for the optional HikerAPI provider."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException
from app.core.security import AuthenticatedPrincipal, get_active_principal_and_db
from app.main import create_app
from app.modules.creators.repository import CreatorRepository
from app.modules.hikerapi.provider import HikerAPIProvider
from app.modules.hikerapi.router import (
    get_hikerapi_profile_store,
    get_hikerapi_service,
)
from app.modules.hikerapi.schemas import HikerAPIPublicProfile
from app.modules.hikerapi.service import HikerAPIProfileStore, HikerAPIService
from app.schemas.common import build_provenance_metadata
from tests.conftest import build_isolated_settings


def _settings(*, token: str | None = "mock-hikerapi-token"):
    return build_isolated_settings(
        app_env="test",
        hikerapi_token=token,
        hikerapi_base_url="https://api.hikerapi.com",
    )


async def test_balance_request_uses_access_key_header_and_safe_path() -> None:
    observed: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        observed.append(request)
        return httpx.Response(
            200,
            json={
                "requests": 1234,
                "rate": 11,
                "currency": "USD",
                "amount": 12.5,
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        provider = HikerAPIProvider(_settings(), http_client=http)
        balance = await provider.get_balance()

    assert balance.requests == 1234
    assert balance.rate == 11
    assert balance.currency == "USD"
    assert balance.amount == 12.5
    assert len(observed) == 1
    assert observed[0].url.path == "/sys/balance"
    assert observed[0].headers["x-access-key"] == "mock-hikerapi-token"
    assert "mock-hikerapi-token" not in str(observed[0].url)


async def test_public_profile_request_validates_username_and_returns_selected_fields() -> None:
    observed: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        observed.append(request)
        return httpx.Response(
            200,
            json={
                "pk": 123456,
                "username": "public.creator",
                "full_name": "Public Creator",
                "is_private": False,
                "is_verified": True,
                "follower_count": 5000,
                "following_count": 250,
                "biography": "Public bio",
                "external_url": "https://example.test",
                "public_email": "should-not-be-returned@example.test",
                "contact_phone_number": "+10000000000",
                "address_street": "Should not be returned",
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        provider = HikerAPIProvider(_settings(), http_client=http)
        profile = await provider.get_public_profile("public.creator")

    assert profile.pk == "123456"
    assert profile.username == "public.creator"
    assert profile.follower_count == 5000
    assert profile.model_dump().get("public_email") is None
    assert profile.model_dump().get("contact_phone_number") is None
    assert profile.model_dump().get("address_street") is None
    assert observed[0].url.path == "/v1/user/by/username"
    assert observed[0].url.params["username"] == "public.creator"
    assert observed[0].headers["x-access-key"] == "mock-hikerapi-token"


async def test_invalid_profile_response_is_rejected_safely() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"pk": None, "username": "public.creator"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        provider = HikerAPIProvider(_settings(), http_client=http)
        with pytest.raises(AppException) as exc:
            await provider.get_public_profile("public.creator")

    assert exc.value.code == "HIKERAPI_INVALID_RESPONSE"
    assert exc.value.status_code == 502


@pytest.mark.parametrize(
    ("http_status", "expected_code", "expected_status"),
    [
        (401, "HIKERAPI_AUTHENTICATION_FAILED", 502),
        (402, "HIKERAPI_INSUFFICIENT_BALANCE", 503),
        (403, "HIKERAPI_PERMISSION_DENIED", 502),
        (429, "HIKERAPI_RATE_LIMITED", 503),
    ],
)
async def test_balance_error_statuses_are_mapped_safely(
    http_status: int,
    expected_code: str,
    expected_status: int,
) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(http_status, json={"detail": "provider secret detail"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        provider = HikerAPIProvider(_settings(), http_client=http)
        with pytest.raises(AppException) as exc:
            await provider.get_balance()

    assert exc.value.code == expected_code
    assert exc.value.status_code == expected_status
    assert "provider secret detail" not in exc.value.message


async def test_profile_not_found_is_mapped_safely() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"detail": "private provider detail"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        provider = HikerAPIProvider(_settings(), http_client=http)
        with pytest.raises(AppException) as exc:
            await provider.get_public_profile("missing.creator")

    assert exc.value.code == "HIKERAPI_PROFILE_NOT_FOUND"
    assert exc.value.status_code == 404
    assert "private provider detail" not in exc.value.message


async def test_timeout_is_mapped_safely() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("mock timeout", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        provider = HikerAPIProvider(_settings(), http_client=http)
        with pytest.raises(AppException) as exc:
            await provider.get_balance()

    assert exc.value.code == "HIKERAPI_TIMEOUT"
    assert exc.value.status_code == 504


async def test_missing_token_fails_closed_without_request() -> None:
    called = False

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        provider = HikerAPIProvider(_settings(token=None), http_client=http)
        with pytest.raises(AppException) as exc:
            await provider.get_balance()

    assert called is False
    assert exc.value.code == "HIKERAPI_NOT_CONFIGURED"
    assert exc.value.status_code == 503


async def test_status_without_token_returns_not_configured_without_request() -> None:
    service = HikerAPIService(HikerAPIProvider(_settings(token=None)))

    status_response = await service.get_status()

    assert status_response.configured is False
    assert status_response.available is False
    assert status_response.balance is None


async def test_hikerapi_profile_store_preserves_public_provenance() -> None:
    source_id = uuid4()
    stored_profile_id = uuid4()
    connection_id = uuid4()
    repository = MagicMock(spec=CreatorRepository)
    repository.get_or_create_hikerapi_data_source = AsyncMock(
        return_value=SimpleNamespace(
            id=source_id,
            license_reference="hikerapi_public_profile",
        )
    )
    repository.get_or_create_hikerapi_connection = AsyncMock(
        return_value=SimpleNamespace(id=connection_id)
    )
    repository.upsert_profile = AsyncMock(
        return_value=SimpleNamespace(id=stored_profile_id)
    )
    store = HikerAPIProfileStore(repository)

    stored_id, provenance = await store.store(
        owner_user_id=uuid4(),
        profile=HikerAPIPublicProfile(
            pk="123",
            username="public.creator",
            full_name="Public Creator",
            follower_count=100,
            following_count=20,
            media_count=30,
        ),
    )

    assert stored_id == stored_profile_id
    assert provenance.source_type == "public_research"
    assert provenance.external_source_ref == "HIKERAPI_PUBLIC"
    assert provenance.is_public_research is True
    upsert_kwargs = repository.upsert_profile.await_args.kwargs
    assert upsert_kwargs["source_type"] == "public_research"
    assert upsert_kwargs["external_source_ref"] == "HIKERAPI_PUBLIC"
    assert upsert_kwargs["social_account_id"] == connection_id
    assert upsert_kwargs["followers_count"] == 100
    assert upsert_kwargs["following_count"] == 20
    assert upsert_kwargs["media_count"] == 30


async def test_hikerapi_profile_store_lists_and_disconnects_owner_connections() -> None:
    owner_id = uuid4()
    profile_id = uuid4()
    source_id = uuid4()
    connection_id = uuid4()
    repository = MagicMock(spec=CreatorRepository)
    repository.list_hikerapi_connections = AsyncMock(
        return_value=[
            (
                SimpleNamespace(
                    id=profile_id,
                    source_id=source_id,
                    username="public.creator",
                    display_name="Public Creator",
                    profile_picture_url="https://example.test/profile.jpg",
                    followers_count=100,
                    following_count=20,
                    media_count=30,
                    collected_at=datetime.now(UTC),
                    license_reference="hikerapi_public_profile",
                    data_freshness="hikerapi_public_snapshot",
                ),
                SimpleNamespace(
                    id=connection_id,
                    last_synced_at=datetime.now(UTC),
                ),
            )
        ]
    )
    repository.disconnect_hikerapi_connection = AsyncMock(return_value=True)
    store = HikerAPIProfileStore(repository)

    connections = await store.list_connections(owner_user_id=owner_id)
    disconnected = await store.disconnect(owner_user_id=owner_id, profile_id=profile_id)

    assert len(connections) == 1
    assert connections[0].profile_id == profile_id
    assert connections[0].social_account_id == connection_id
    assert connections[0].connection_status == "connected"
    assert connections[0].sync_status == "synced"
    assert connections[0].provenance.external_source_ref == "HIKERAPI_PUBLIC"
    assert disconnected is True
    repository.list_hikerapi_connections.assert_awaited_once_with(owner_user_id=owner_id)
    repository.disconnect_hikerapi_connection.assert_awaited_once_with(
        owner_user_id=owner_id,
        profile_id=profile_id,
    )


def test_hikerapi_base_url_validation() -> None:
    settings = _settings()
    assert settings.hikerapi_base_url == "https://api.hikerapi.com"

    with pytest.raises(ValidationError, match="HIKERAPI_BASE_URL"):
        build_isolated_settings(
            app_env="test",
            hikerapi_base_url="http://api.hikerapi.com",
        )


async def test_authenticated_hikerapi_status_and_profile_endpoints() -> None:
    settings = _settings()
    observed: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        observed.append(request)
        if request.url.path == "/sys/balance":
            return httpx.Response(
                200,
                json={"requests": 42, "rate": 5, "currency": "USD", "amount": 1.25},
            )
        if request.url.path == "/v1/user/by/username":
            return httpx.Response(
                200,
                json={
                    "pk": "123",
                    "username": "public.creator",
                    "full_name": "Public Creator",
                    "follower_count": 100,
                    "public_email": "must-not-be-returned@example.test",
                },
            )
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as mock_http:
        service = HikerAPIService(HikerAPIProvider(settings, http_client=mock_http))
        app = create_app(settings_override=settings)
        db = AsyncMock(spec=AsyncSession)
        profile_store = AsyncMock(spec=HikerAPIProfileStore)
        profile_id = uuid4()
        profile_store.list_connections.return_value = []
        profile_store.disconnect.return_value = True
        provenance = build_provenance_metadata(
            source_type="public_research",
            source_id=uuid4(),
            external_source_ref="HIKERAPI_PUBLIC",
            collected_at=datetime.now(UTC),
            license_reference="hikerapi_public_profile",
            data_freshness="hikerapi_public_snapshot",
        )
        profile_store.store.return_value = (profile_id, provenance)

        async def fake_auth_context():
            return (
                AuthenticatedPrincipal(user_id=uuid4(), role="creator"),
                db,
            )

        app.dependency_overrides[get_active_principal_and_db] = fake_auth_context
        app.dependency_overrides[get_hikerapi_service] = lambda: service
        app.dependency_overrides[get_hikerapi_profile_store] = lambda: profile_store

        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            status_response = await client.get("/api/v1/hikerapi/status")
            assert status_response.status_code == 200
            assert status_response.json()["configured"] is True
            assert status_response.json()["available"] is True
            assert status_response.json()["balance"]["requests"] == 42

            profile_response = await client.get(
                "/api/v1/hikerapi/public-profile",
                params={"username": "public.creator"},
            )
            assert profile_response.status_code == 200
            profile_payload = profile_response.json()["profile"]
            assert profile_payload["pk"] == "123"
            assert profile_payload["username"] == "public.creator"
            assert "public_email" not in profile_payload
            assert profile_response.json()["stored_profile_id"] == str(profile_id)
            assert profile_response.json()["provenance"]["external_source_ref"] == (
                "HIKERAPI_PUBLIC"
            )

            invalid_username = await client.get(
                "/api/v1/hikerapi/public-profile",
                params={"username": "bad username"},
            )
            assert invalid_username.status_code == 422

            connections_response = await client.get("/api/v1/hikerapi/connections")
            assert connections_response.status_code == 200
            assert connections_response.json() == {"items": []}

            disconnect_response = await client.delete(
                f"/api/v1/hikerapi/connections/{profile_id}",
                headers={
                    "Origin": "http://localhost:3000",
                    "Cookie": "cm_csrf_token=mock-csrf",
                    "X-CSRF-Token": "mock-csrf",
                },
            )
            assert disconnect_response.status_code == 200
            assert disconnect_response.json()["disconnected"] is True
            assert disconnect_response.json()["historical_data_preserved"] is True

    assert [request.url.path for request in observed] == [
        "/sys/balance",
        "/v1/user/by/username",
    ]
    profile_store.store.assert_awaited_once()
    profile_store.list_connections.assert_awaited_once()
    profile_store.disconnect.assert_awaited_once()
    assert db.commit.await_count == 3


async def test_hikerapi_endpoints_require_authentication() -> None:
    settings = _settings()
    app = create_app(settings_override=settings)

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/api/v1/hikerapi/status")

    assert response.status_code == 401
