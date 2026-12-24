"""Tests for centralized error envelope, log redaction, CORS allowlists, and CSRF checks."""

import uuid

from fastapi import APIRouter, Depends
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.logging import redact_sensitive_fields
from app.core.security import (
    AuthenticatedPrincipal,
    create_access_token,
    get_current_principal,
    verify_allowed_origin,
    verify_csrf_request,
)
from app.main import create_app
from tests.conftest import build_isolated_settings


def test_redact_sensitive_fields_scrubs_secrets() -> None:
    event = {
        "event": "auth_attempt",
        "email": "creator@example.com",
        "password": "my-secret-password",
        "access_token": "tok_123",
        "refresh_token_hash": "hash_999",
        "csrf_token": "csrf_abc",
        "jwt_signing_key": "signing_xyz",
        "oauth_secret_key": "sec_456",
        "signed_request": "sig.payload",
        "oauth_code": "ig_auth_code_123",
        "database_url": "postgresql+asyncpg://user:pass@host:5432/db",
        "direct_database_url": "postgresql+asyncpg://user:pass@direct-host:5432/db",
    }
    redacted = redact_sensitive_fields(None, "info", event)
    assert redacted["email"] == "creator@example.com"
    assert redacted["password"] == "[REDACTED]"
    assert redacted["access_token"] == "[REDACTED]"
    assert redacted["refresh_token_hash"] == "[REDACTED]"
    assert redacted["csrf_token"] == "[REDACTED]"
    assert redacted["jwt_signing_key"] == "[REDACTED]"
    assert redacted["oauth_secret_key"] == "[REDACTED]"
    assert redacted["signed_request"] == "[REDACTED]"
    assert redacted["oauth_code"] == "[REDACTED]"
    assert redacted["database_url"] == "[REDACTED]"
    assert redacted["direct_database_url"] == "[REDACTED]"


def test_redact_sensitive_fields_scrubs_instagram_and_vault_secrets() -> None:
    event = {
        "event": "oauth_exchange_debug",
        "status_code": 200,
        "error_code": "NONE",
        "request_id": "req_safe_123",
        "instagram_access_token": "ig_tok_secret",
        "short_lived_token": "sl_tok_secret",
        "long_lived_token": "ll_tok_secret",
        "instagram_app_secret": "ig_app_sec",
        "meta_app_secret": "meta_app_sec",
        "app_secret": "app_sec",
        "client_secret": "cli_sec",
        "code": "AQB_raw_code",
        "auth_code": "AQB_auth_code",
        "authorization_code": "AQB_authorization_code",
        "token_encryption_key": "fernet_key_1",
        "token_encryption_previous_keys": "fernet_key_0",
        "encryption_key": "enc_key",
        "fernet_key": "f_key",
        "data_deletion_hash_pepper": "pepper_val",
        "raw_signed_request": "sig.payload",
        "code_verifier": "pkce_verifier_secret",
        "nonce": "oidc_nonce_secret",
        "verification_token": "email_verify_raw_token",
        "reset_token": "password_reset_raw_token",
        "id_token": "raw.oidc.jwt",
    }
    redacted = redact_sensitive_fields(None, "info", event)
    assert redacted["event"] == "oauth_exchange_debug"
    assert redacted["status_code"] == 200
    assert redacted["error_code"] == "NONE"
    assert redacted["request_id"] == "req_safe_123"
    for secret_field in (
        "instagram_access_token",
        "short_lived_token",
        "long_lived_token",
        "instagram_app_secret",
        "meta_app_secret",
        "app_secret",
        "client_secret",
        "code",
        "auth_code",
        "authorization_code",
        "token_encryption_key",
        "token_encryption_previous_keys",
        "encryption_key",
        "fernet_key",
        "data_deletion_hash_pepper",
        "raw_signed_request",
        "code_verifier",
        "nonce",
        "verification_token",
        "reset_token",
        "id_token",
    ):
        assert redacted[secret_field] == "[REDACTED]"


async def test_centralized_exception_envelope_and_no_leakage(test_settings: Settings) -> None:
    app = create_app(settings_override=test_settings)
    probe = APIRouter()

    @probe.get("/probe/app-error")
    async def raise_app_error() -> None:
        raise AppException(code="CUSTOM_DENIED", message="Denied.", status_code=403)

    @probe.get("/probe/crash")
    async def raise_crash() -> None:
        raise RuntimeError("sensitive internal trace token=abc123")

    app.include_router(probe)
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        r1 = await client.get("/probe/app-error")
        assert r1.status_code == 403
        assert r1.json()["error"]["code"] == "CUSTOM_DENIED"
        assert r1.json()["error"]["request_id"].startswith("req_")

        r2 = await client.get("/probe/crash")
        assert r2.status_code == 500
        assert r2.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
        assert "token=abc123" not in r2.text


async def test_cors_explicit_allowlist_and_csrf_validation(test_settings: Settings) -> None:
    app = create_app(settings_override=test_settings)
    probe = APIRouter()

    @probe.post("/probe/mutate", dependencies=[Depends(verify_csrf_request)])
    async def mutate() -> dict[str, bool]:
        return {"ok": True}

    app.include_router(probe)
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        preflight_ok = await client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "X-CSRF-Token,Content-Type",
            },
        )
        assert preflight_ok.status_code == 200
        assert preflight_ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
        assert "*" not in (preflight_ok.headers.get("access-control-allow-methods") or "")
        assert "*" not in (preflight_ok.headers.get("access-control-allow-headers") or "")

        preflight_bad = await client.options(
            "/api/v1/health",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert preflight_bad.headers.get("access-control-allow-origin") is None

        csrf_missing = await client.post(
            "/probe/mutate",
            headers={"Origin": "http://localhost:3000"},
        )
        assert csrf_missing.status_code == 403
        assert csrf_missing.json()["error"]["code"] == "CSRF_TOKEN_INVALID"

        client.cookies.set("cm_csrf_token", "abc")
        csrf_bad_origin = await client.post(
            "/probe/mutate",
            headers={"Origin": "https://evil.example.com", "X-CSRF-Token": "abc"},
        )
        assert csrf_bad_origin.status_code == 403
        assert csrf_bad_origin.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"

        csrf_missing_origin = await client.post(
            "/probe/mutate",
            headers={"X-CSRF-Token": "abc"},
        )
        assert csrf_missing_origin.status_code == 403
        assert csrf_missing_origin.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"

        # Valid Origin + matching double-submit CSRF cookie and header succeeds
        csrf_valid_origin = await client.post(
            "/probe/mutate",
            headers={"Origin": "http://localhost:3000", "X-CSRF-Token": "abc"},
        )
        assert csrf_valid_origin.status_code == 200
        assert csrf_valid_origin.json() == {"ok": True}

        # Missing Origin with allowed Referer + matching CSRF tokens succeeds
        csrf_valid_referer = await client.post(
            "/probe/mutate",
            headers={
                "Referer": "http://localhost:3000/dashboard/overview",
                "X-CSRF-Token": "abc",
            },
        )
        assert csrf_valid_referer.status_code == 200
        assert csrf_valid_referer.json() == {"ok": True}

        # Missing Origin with disallowed Referer is rejected
        csrf_bad_referer = await client.post(
            "/probe/mutate",
            headers={
                "Referer": "https://evil.example.com/phish",
                "X-CSRF-Token": "abc",
            },
        )
        assert csrf_bad_referer.status_code == 403
        assert csrf_bad_referer.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"


async def test_https_localhost_origin_is_allowed_without_weakening_csrf() -> None:
    settings = build_isolated_settings(
        app_env="development",
        cors_origins="http://localhost:3000",
    )
    app = create_app(settings_override=settings)
    probe = APIRouter()

    @probe.post("/probe/signup", dependencies=[Depends(verify_allowed_origin)])
    async def signup_probe() -> dict[str, bool]:
        return {"ok": True}

    @probe.post("/probe/csrf", dependencies=[Depends(verify_csrf_request)])
    async def csrf_probe() -> dict[str, bool]:
        return {"ok": True}

    app.include_router(probe)
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        allowed_origin = "https://localhost:3000"
        accepted = await client.post(
            "/probe/signup",
            headers={"Origin": allowed_origin},
        )
        assert accepted.status_code == 200

        rejected_origins = (
            "https://127.0.0.1:3000",
            "https://evil.example.com",
        )
        for origin in rejected_origins:
            rejected = await client.post(
                "/probe/signup",
                headers={"Origin": origin},
            )
            assert rejected.status_code == 403
            assert rejected.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"

        missing_token = await client.post(
            "/probe/csrf",
            headers={"Origin": allowed_origin},
        )
        assert missing_token.status_code == 403
        assert missing_token.json()["error"]["code"] == "CSRF_TOKEN_INVALID"

        client.cookies.set("cm_csrf_token", "test-token")
        valid_token = await client.post(
            "/probe/csrf",
            headers={"Origin": allowed_origin, "X-CSRF-Token": "test-token"},
        )
        assert valid_token.status_code == 200

        allowed_preflight = await client.options(
            "/probe/signup",
            headers={
                "Origin": allowed_origin,
                "Access-Control-Request-Method": "POST",
            },
        )
        assert allowed_preflight.headers.get("access-control-allow-origin") == allowed_origin


async def test_custom_access_cookie_name_extraction() -> None:
    custom_settings = build_isolated_settings(
        app_env="test",
        access_cookie_name="custom_cm_access",
        jwt_signing_key="test-custom-cookie-signing-key-32-chars",
    )
    app = create_app(settings_override=custom_settings)
    app.dependency_overrides[get_settings] = lambda: custom_settings
    probe = APIRouter()

    @probe.get("/probe/me")
    async def read_me(
        principal: AuthenticatedPrincipal = Depends(get_current_principal),  # noqa: B008
    ) -> dict[str, str]:
        return {"user_id": str(principal.user_id), "role": principal.role}

    app.include_router(probe)
    user_id = uuid.uuid4()
    token = create_access_token(user_id, "creator", settings=custom_settings)
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Default cookie name is ignored when access_cookie_name is customized
        client.cookies.set("cm_access_token", token)
        wrong_cookie = await client.get("/probe/me")
        assert wrong_cookie.status_code == 401

        client.cookies.clear()
        client.cookies.set("custom_cm_access", token)
        right_cookie = await client.get("/probe/me")
        assert right_cookie.status_code == 200
        assert right_cookie.json() == {"user_id": str(user_id), "role": "creator"}
