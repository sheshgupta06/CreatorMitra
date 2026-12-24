"""Focused tests for the Instagram Facebook Login for Business Unified Login client."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from app.api.v1.auth import get_auth_rate_limiter, get_oauth_state_store
from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.security import AuthenticatedPrincipal, get_active_principal_and_db
from app.main import create_app
from app.modules.auth.oauth_state import (
    InMemoryOAuthStateStore,
    OAuthStateBundle,
)
from app.modules.auth.rate_limiter import (
    AuthRateLimiter,
    InMemoryRateLimitStore,
    RateLimitPolicy,
)
from app.modules.instagram import router as instagram_router_module
from app.modules.instagram.provider import InstagramUnifiedLoginClient
from app.modules.instagram.router import (
    _callback_redirect_response,
    get_instagram_oauth_client,
)
from app.modules.instagram.service import effective_account_connection_status
from tests.conftest import build_isolated_settings


def _settings():
    return build_isolated_settings(
        app_env="test",
        meta_app_id="meta-app-id",
        meta_app_secret="meta-app-secret-value",
        meta_login_config_id="meta-unified-login-config",
        meta_redirect_uri="https://localhost:3000/api/v1/auth/instagram/callback",
        instagram_api_version="v27.0",
    )


def test_authorization_url_uses_business_login_config_and_no_legacy_scopes() -> None:
    client = InstagramUnifiedLoginClient(_settings())

    url = client.build_authorization_url("opaque-state-12345678901234567890")
    parsed = urlsplit(url)
    params = parse_qs(parsed.query)

    assert parsed.scheme == "https"
    assert parsed.netloc == "www.facebook.com"
    assert parsed.path == "/dialog/oauth"
    assert params == {
        "client_id": ["meta-app-id"],
        "config_id": ["meta-unified-login-config"],
        "redirect_uri": [
            "https://localhost:3000/api/v1/auth/instagram/callback"
        ],
        "response_type": ["code"],
        "state": ["opaque-state-12345678901234567890"],
    }


def test_missing_unified_login_configuration_fails_closed() -> None:
    client = InstagramUnifiedLoginClient(
        build_isolated_settings(app_env="test")
    )
    with pytest.raises(AppException) as unavailable:
        client.build_authorization_url("opaque-state-12345678901234567890")
    assert unavailable.value.code == "INSTAGRAM_OAUTH_UNAVAILABLE"
    assert unavailable.value.status_code == 503


def test_callback_redirect_uses_configured_https_frontend_origin() -> None:
    settings = _settings().model_copy(update={"frontend_base_url": "https://localhost:3000"})

    response = _callback_redirect_response(settings, "/reel-studio", result="connected")

    assert response.headers["location"] == (
        "https://localhost:3000/reel-studio?instagram=connected"
    )


async def test_https_mocked_oauth_start_and_callback_round_trip(monkeypatch) -> None:
    settings = build_isolated_settings(
        app_env="test",
        frontend_base_url="https://localhost:3000",
        cors_origins="https://localhost:3000",
        meta_app_id="meta-app-id",
        meta_app_secret="meta-app-secret-value",
        meta_login_config_id="meta-unified-login-config",
        meta_redirect_uri="https://localhost:3000/api/v1/auth/instagram/callback",
        instagram_api_version="v27.0",
    )
    owner_user_id = uuid4()
    state_store = InMemoryOAuthStateStore()
    observed_requests: list[httpx.Request] = []

    def meta_handler(request: httpx.Request) -> httpx.Response:
        observed_requests.append(request)
        if request.url.path.endswith("/oauth/access_token"):
            return httpx.Response(
                200,
                json={
                    "access_token": "private-mock-token",
                    "token_type": "bearer",
                    "expires_in": 3600,
                },
            )
        if request.url.path.endswith("/me"):
            return httpx.Response(200, json={"client_business_id": "business-42"})
        if request.url.path.endswith("/me/assigned_instagram_accounts"):
            return httpx.Response(
                200,
                json={"data": [{"id": "instagram-42", "username": "creator_test"}]},
            )
        return httpx.Response(404)

    provider_http = httpx.AsyncClient(transport=httpx.MockTransport(meta_handler))
    oauth_client = InstagramUnifiedLoginClient(settings, http_client=provider_http)
    rate_limiter = AuthRateLimiter(
        store=InMemoryRateLimitStore(),
        policies={
            "instagram_oauth_start": RateLimitPolicy(
                name="instagram_oauth_start",
                limit=10,
                window_seconds=900,
            ),
            "instagram_oauth_callback": RateLimitPolicy(
                name="instagram_oauth_callback",
                limit=10,
                window_seconds=900,
            ),
        },
    )

    async def fake_auth_context():
        return AuthenticatedPrincipal(user_id=owner_user_id, role="creator"), None

    async def fake_persist_connected_accounts(
        _db,
        *,
        settings,
        owner_user_id,
        config_id,
        client_business_id,
        token,
        accounts,
    ) -> int:
        assert settings is not None
        assert owner_user_id == owner_user_id_expected
        assert config_id == "meta-unified-login-config"
        assert client_business_id == "business-42"
        assert token.access_token == "private-mock-token"
        return len(accounts)

    owner_user_id_expected = owner_user_id
    monkeypatch.setattr(
        instagram_router_module,
        "persist_connected_accounts",
        fake_persist_connected_accounts,
    )
    app = create_app(settings_override=settings)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_active_principal_and_db] = fake_auth_context
    app.dependency_overrides[get_oauth_state_store] = lambda: state_store
    app.dependency_overrides[get_auth_rate_limiter] = lambda: rate_limiter
    app.dependency_overrides[get_instagram_oauth_client] = lambda: oauth_client

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="https://localhost:3000",
        ) as client:
            csrf_headers = {
                "Origin": "https://localhost:3000",
                "Cookie": "cm_csrf_token=mock-csrf",
                "X-CSRF-Token": "mock-csrf",
            }
            started = await client.post(
                "/api/v1/auth/instagram/connect",
                headers=csrf_headers,
            )
            assert started.status_code == 200
            authorization_url = started.json()["authorization_url"]
            query = parse_qs(urlsplit(authorization_url).query)
            assert query["redirect_uri"] == [
                "https://localhost:3000/api/v1/auth/instagram/callback"
            ]
            assert query["config_id"] == ["meta-unified-login-config"]
            state = query["state"][0]

            callback = await client.get(
                "/api/v1/auth/instagram/callback",
                params={"state": state, "code": "mock-auth-code"},
            )
            assert callback.status_code == 303
            assert callback.headers["location"] == (
                "https://localhost:3000/reel-studio?instagram=connected"
            )
            assert "private-mock-token" not in callback.headers["location"]
            exchange_request = observed_requests[0]
            assert exchange_request.url.path.endswith("/oauth/access_token")
            assert exchange_request.url.params["redirect_uri"] == query["redirect_uri"][0]

            replay = await client.get(
                "/api/v1/auth/instagram/callback",
                params={"state": state, "code": "mock-auth-code"},
            )
            assert replay.status_code == 303
            assert "instagram_error=invalid_state" in replay.headers["location"]
    finally:
        await provider_http.aclose()


def test_effective_account_status_handles_expiry_and_non_expiring_tokens() -> None:
    now = datetime.now(UTC)

    assert effective_account_connection_status("connected", "connected", None, now=now) == (
        "connected"
    )
    assert effective_account_connection_status(
        "connected",
        "connected",
        now + timedelta(seconds=1),
        now=now,
    ) == "connected"
    assert effective_account_connection_status(
        "connected",
        "connected",
        now,
        now=now,
    ) == "expired"
    assert effective_account_connection_status(
        "disconnected",
        "connected",
        now - timedelta(seconds=1),
        now=now,
    ) == "disconnected"
    assert effective_account_connection_status(
        "connected",
        "revoked",
        now - timedelta(seconds=1),
        now=now,
    ) == "revoked"


async def test_code_exchange_uses_graph_oauth_access_token_endpoint() -> None:
    observed: list[httpx.Request] = []
    settings = _settings()

    def handler(request: httpx.Request) -> httpx.Response:
        observed.append(request)
        return httpx.Response(
            200,
            json={
                "access_token": "private-meta-token-value",
                "token_type": "bearer",
                "expires_in": 3600,
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        token = await InstagramUnifiedLoginClient(settings, http_client=http).exchange_code(
            "authorization-code-value"
        )

    assert token.access_token == "private-meta-token-value"
    assert token.expires_in == 3600
    assert "/v27.0/oauth/access_token" in str(observed[0].url)
    assert observed[0].url.params["client_secret"] == "meta-app-secret-value"
    assert observed[0].url.params["code"] == "authorization-code-value"
    assert observed[0].url.params["redirect_uri"] == settings.meta_redirect_uri
    assert "private-meta-token-value" not in repr(token)


async def test_discovery_uses_business_and_assigned_instagram_account_endpoints() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/me"):
            return httpx.Response(200, json={"client_business_id": "business-42"})
        if request.url.params.get("after") == "cursor-1":
            return httpx.Response(
                200,
                json={
                    "data": [{"id": "instagram-2", "username": "creator_two"}],
                },
            )
        return httpx.Response(
            200,
            json={
                "data": [{"id": "instagram-1", "username": "creator_one"}],
                "paging": {
                    "cursors": {"after": "cursor-1"},
                    "next": "https://graph.facebook.com/opaque-next",
                },
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        business_id, accounts = await InstagramUnifiedLoginClient(
            _settings(), http_client=http
        ).discover_accounts("private-meta-token-value")

    assert business_id == "business-42"
    assert [(account.instagram_user_id, account.username) for account in accounts] == [
        ("instagram-1", "creator_one"),
        ("instagram-2", "creator_two"),
    ]
    assert requests[0].url.path == "/v27.0/me"
    assert requests[1].url.path == "/v27.0/me/assigned_instagram_accounts"
    assert requests[2].url.params["after"] == "cursor-1"
    assert all(
        request.url.params["access_token"] == "private-meta-token-value"
        for request in requests[1:]
    )


async def test_provider_rate_limit_is_sanitized_and_empty_discovery_fails_closed() -> None:
    def rate_limited(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": {"code": 4, "message": "secret details"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(rate_limited)) as http:
        client = InstagramUnifiedLoginClient(_settings(), http_client=http)
        with pytest.raises(AppException) as limited:
            await client.exchange_code("authorization-code-value")

    assert limited.value.code == "META_RATE_LIMITED"
    assert "secret details" not in str(limited.value)

    def no_accounts(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/me"):
            return httpx.Response(200, json={"client_business_id": "business-42"})
        return httpx.Response(200, json={"data": []})

    async with httpx.AsyncClient(transport=httpx.MockTransport(no_accounts)) as http:
        with pytest.raises(AppException) as missing:
            await InstagramUnifiedLoginClient(_settings(), http_client=http).discover_accounts(
                "private-meta-token-value"
            )

    assert missing.value.code == "INSTAGRAM_ACCOUNT_NOT_FOUND"
    assert missing.value.status_code == 409


async def test_missing_permission_and_invalid_expiry_fail_without_provider_details() -> None:
    def permission_denied(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400,
            json={"error": {"code": 10, "message": "permission detail must stay private"}},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(permission_denied)) as http:
        with pytest.raises(AppException) as denied:
            await InstagramUnifiedLoginClient(_settings(), http_client=http).exchange_code(
                "authorization-code-value"
            )
    assert denied.value.code == "META_PERMISSION_REQUIRED"
    assert denied.value.status_code == 403
    assert "permission detail" not in str(denied.value)

    def expired_token(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": {"code": 190}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(expired_token)) as http:
        with pytest.raises(AppException) as expired:
            await InstagramUnifiedLoginClient(_settings(), http_client=http).discover_accounts(
                "private-meta-token-value"
            )
    assert expired.value.code == "META_TOKEN_EXPIRED"
    assert expired.value.status_code == 401

    def invalid_expiry(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"access_token": "private-token", "expires_in": "not-an-integer"},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(invalid_expiry)) as http:
        with pytest.raises(AppException) as invalid:
            await InstagramUnifiedLoginClient(_settings(), http_client=http).exchange_code(
                "authorization-code-value"
            )
    assert invalid.value.code == "META_PROVIDER_RESPONSE_INVALID"


async def test_oauth_state_namespaces_are_single_use_and_owner_bound() -> None:
    store = InMemoryOAuthStateStore()
    bundle = OAuthStateBundle(
        mode="account_link",
        code_verifier=None,
        nonce=None,
        next_path="/reel-studio",
        expires_at_ts=4_000_000_000,
        owner_user_id="user-123",
    )
    await store.save_state("same-state", bundle, namespace="instagram")

    assert await store.pop_state("same-state") is None
    assert await store.pop_state("same-state", namespace="instagram") == bundle
    assert await store.pop_state("same-state", namespace="instagram") is None
