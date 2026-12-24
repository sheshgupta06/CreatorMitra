"""Unit, security, and isolated PostgreSQL tests for Milestone 2B.1 platform auth."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import sys
import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import parse_qs, urlsplit

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import ValidationError
from scripts.bootstrap_super_admin import bootstrap_super_admin_with_engine
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.exceptions import AppException
from app.database.session import create_engine_from_settings
from app.models.core import OAuthToken, SocialAccount, User, UserSession, UserVerificationToken
from app.modules.auth.email_service import InMemoryEmailSender, UnconfiguredEmailSender
from app.modules.auth.google_oauth import GoogleOIDCClient, generate_pkce_challenge
from app.modules.auth.password_service import Argon2Parameters, PasswordService
from app.modules.auth.platform_auth_service import PlatformAuthService
from app.modules.auth.rate_limiter import AuthRateLimiter, InMemoryRateLimitStore, RateLimitPolicy
from app.modules.auth.schemas import (
    ForgotPasswordRequest,
    GoogleLinkConfirmRequest,
    LoginRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    SignupRequest,
    VerifyEmailRequest,
)
from app.modules.auth.session_service import SessionService
from app.modules.auth.verification_service import (
    VerificationTokenService,
    hash_verification_token,
)
from tests.conftest import build_isolated_settings
from tests.test_database_integration import build_isolated_alembic_env, get_isolated_test_db_url
from tests.test_rls_and_runtime_role import LOCAL_APP_ROLE_PW, build_local_runtime_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
FAST_TEST_ARGON2 = Argon2Parameters(memory_cost_kib=16384, time_cost=1, parallelism=1)


def _generate_rsa_jwk_pair(kid: str = "google-test-kid-1") -> tuple[bytes, dict[str, Any]]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem_private = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key()))
    public_jwk["kid"] = kid
    public_jwk["use"] = "sig"
    public_jwk["alg"] = "RS256"
    return pem_private, {"keys": [public_jwk]}


def _sign_google_id_token(
    *,
    private_pem: bytes,
    kid: str,
    aud: str,
    iss: str,
    sub: str,
    email: str,
    email_verified: bool,
    nonce: str | None,
    exp_delta: timedelta = timedelta(minutes=10),
) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "iss": iss,
        "aud": aud,
        "sub": sub,
        "email": email,
        "email_verified": email_verified,
        "name": "Creator Test",
        "iat": int(now.timestamp()),
        "exp": int((now + exp_delta).timestamp()),
    }
    if nonce is not None:
        payload["nonce"] = nonce
    return str(jwt.encode(payload, private_pem, algorithm="RS256", headers={"kid": kid}))


def _extract_token_from_url(url: str | None) -> str:
    assert url is not None
    query = parse_qs(urlsplit(url).query)
    return query["token"][0]


async def test_signup_email_delivery_failure_fails_closed_before_database_write() -> None:
    db = AsyncMock(spec=AsyncSession)
    service = PlatformAuthService(
        db=db,
        settings=build_isolated_settings(app_env="test", email_verification_required=True),
        password_service=PasswordService(FAST_TEST_ARGON2),
        token_service=AsyncMock(spec=VerificationTokenService),
        email_sender=UnconfiguredEmailSender(provider="disabled"),
        session_service=AsyncMock(spec=SessionService),
        google_client=MagicMock(spec=GoogleOIDCClient),
    )

    with pytest.raises(AppException) as exc:
        await service.signup_email(
            SignupRequest(
                email="delivery-failure@example.com",
                password="Delivery-Failure-Password-1!",
            )
        )

    assert exc.value.code == "EMAIL_DELIVERY_UNAVAILABLE"
    assert exc.value.status_code == 503
    db.begin_nested.assert_not_called()
    db.execute.assert_not_called()


async def test_signin_unverified_user_keeps_verification_gate() -> None:
    password_service = PasswordService(FAST_TEST_ARGON2)
    password = "Verified-User-Password-1!"
    user_id = uuid.uuid4()
    row = SimpleNamespace(
        out_user_id=user_id,
        out_email="unverified@example.com",
        out_password_hash=password_service.hash_password(password),
        out_auth_provider="email",
        out_is_email_verified=False,
        out_is_active=True,
        out_role="creator",
    )
    lookup_result = MagicMock()
    lookup_result.one_or_none.return_value = row
    db = AsyncMock(spec=AsyncSession)
    db.execute.return_value = lookup_result
    session_service = AsyncMock(spec=SessionService)
    service = PlatformAuthService(
        db=db,
        settings=build_isolated_settings(app_env="test"),
        password_service=password_service,
        token_service=AsyncMock(spec=VerificationTokenService),
        email_sender=InMemoryEmailSender(),
        session_service=session_service,
        google_client=MagicMock(spec=GoogleOIDCClient),
    )

    with pytest.raises(AppException) as exc:
        await service.login_email(LoginRequest(email=row.out_email, password=password))

    assert exc.value.code == "EMAIL_VERIFICATION_REQUIRED"
    assert exc.value.status_code == 403
    session_service.create_session.assert_not_called()


def test_argon2id_hashing_verification_policy_and_rehash() -> None:
    svc = PasswordService(FAST_TEST_ARGON2)
    h1 = svc.hash_password("CreatorMitra-Strong-Pass-99!")
    h2 = svc.hash_password("CreatorMitra-Strong-Pass-99!")
    assert h1.startswith("$argon2id$v=19$m=16384,t=1,p=1$")
    assert h1 != h2
    assert svc.verify_password("CreatorMitra-Strong-Pass-99!", h1) is True
    assert svc.verify_password("Wrong-Password-123!", h1) is False
    assert svc.verify_password("Wrong-Password-123!", None) is False
    assert svc.verify_dummy("any-password") is False
    assert svc.needs_rehash(h1) is False

    stronger_svc = PasswordService(
        Argon2Parameters(memory_cost_kib=65536, time_cost=3, parallelism=1)
    )
    assert stronger_svc.needs_rehash(h1) is True

    with pytest.raises(AppException):
        svc.validate_password_policy("short", email="a@example.com")
    with pytest.raises(AppException):
        svc.validate_password_policy("   " * 5, email="a@example.com")
    with pytest.raises(AppException):
        svc.validate_password_policy("creator@example.com", email="Creator@example.com")


def test_signup_schema_rejects_client_supplied_role_or_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        SignupRequest.model_validate(
            {
                "email": "attacker@example.com",
                "password": "StrongPassword!123",
                "role": "admin",
            }
        )


async def test_google_oidc_pkce_exchange_and_claims_validation() -> None:
    private_pem, jwks = _generate_rsa_jwk_pair()
    challenge = generate_pkce_challenge()
    expected_digest = hashlib.sha256(challenge.code_verifier.encode("ascii")).digest()
    expected_challenge = base64.urlsafe_b64encode(expected_digest).decode("ascii").rstrip("=")
    assert challenge.code_challenge == expected_challenge

    settings = build_isolated_settings(
        app_env="test",
        google_client_id="cm-google-client-id",
        google_client_secret="cm-google-client-secret-value",
        google_redirect_uri="http://localhost:3000/api/v1/auth/google/callback",
    )

    valid_id_token = _sign_google_id_token(
        private_pem=private_pem,
        kid="google-test-kid-1",
        aud="cm-google-client-id",
        iss="https://accounts.google.com",
        sub="google-sub-12345",
        email="Creator.Test@gmail.com",
        email_verified=True,
        nonce=challenge.nonce,
    )

    captured_form: dict[str, str] = {}

    def _mock_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/token":
            parsed = {k: v[0] for k, v in parse_qs(request.content.decode("utf-8")).items()}
            captured_form.update(parsed)
            return httpx.Response(200, json={"id_token": valid_id_token, "token_type": "Bearer"})
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(_mock_handler)) as mock_http:
        client = GoogleOIDCClient(
            settings,
            http_client=mock_http,
            jwks_provider=lambda _url: jwks,
        )
        auth_url = client.build_authorization_url(challenge)
        qs = parse_qs(urlsplit(auth_url).query)
        assert qs["code_challenge_method"] == ["S256"]
        assert qs["nonce"] == [challenge.nonce]
        assert qs["state"] == [challenge.state]

        exchanged = await client.exchange_code(
            code="google-auth-code", code_verifier=challenge.code_verifier
        )
        assert exchanged == valid_id_token
        assert captured_form["code_verifier"] == challenge.code_verifier

        claims = await client.verify_id_token(
            id_token=exchanged, expected_nonce=challenge.nonce, require_nonce=True
        )
        assert claims.sub == "google-sub-12345"
        assert claims.email == "creator.test@gmail.com"
        assert claims.email_verified is True

        # Reject wrong nonce, unverified email, wrong issuer, wrong audience, and expired token
        with pytest.raises(AppException, match="verified"):
            await client.verify_id_token(
                id_token=exchanged, expected_nonce="wrong-nonce", require_nonce=True
            )

        unverified_tok = _sign_google_id_token(
            private_pem=private_pem,
            kid="google-test-kid-1",
            aud="cm-google-client-id",
            iss="https://accounts.google.com",
            sub="google-sub-12345",
            email="creator@gmail.com",
            email_verified=False,
            nonce=challenge.nonce,
        )
        with pytest.raises(AppException) as exc_unverified:
            await client.verify_id_token(
                id_token=unverified_tok, expected_nonce=challenge.nonce, require_nonce=True
            )
        assert exc_unverified.value.code == "GOOGLE_EMAIL_NOT_VERIFIED"

        bad_iss_tok = _sign_google_id_token(
            private_pem=private_pem,
            kid="google-test-kid-1",
            aud="cm-google-client-id",
            iss="https://evil-idp.example.com",
            sub="google-sub-12345",
            email="creator@gmail.com",
            email_verified=True,
            nonce=challenge.nonce,
        )
        with pytest.raises(AppException):
            await client.verify_id_token(
                id_token=bad_iss_tok, expected_nonce=challenge.nonce, require_nonce=True
            )

        bad_aud_tok = _sign_google_id_token(
            private_pem=private_pem,
            kid="google-test-kid-1",
            aud="different-client-id",
            iss="https://accounts.google.com",
            sub="google-sub-12345",
            email="creator@gmail.com",
            email_verified=True,
            nonce=challenge.nonce,
        )
        with pytest.raises(AppException):
            await client.verify_id_token(
                id_token=bad_aud_tok, expected_nonce=challenge.nonce, require_nonce=True
            )

        expired_tok = _sign_google_id_token(
            private_pem=private_pem,
            kid="google-test-kid-1",
            aud="cm-google-client-id",
            iss="https://accounts.google.com",
            sub="google-sub-12345",
            email="creator@gmail.com",
            email_verified=True,
            nonce=challenge.nonce,
            exp_delta=timedelta(minutes=-5),
        )
        with pytest.raises(AppException):
            await client.verify_id_token(
                id_token=expired_tok, expected_nonce=challenge.nonce, require_nonce=True
            )


async def test_auth_rate_limiter_sliding_window() -> None:
    limiter = AuthRateLimiter(
        store=InMemoryRateLimitStore(),
        policies={"login": RateLimitPolicy(name="login", limit=3, window_seconds=60)},
    )
    await limiter.enforce("login", "127.0.0.1:creator@example.com", now_ts=1000.0)
    await limiter.enforce("login", "127.0.0.1:creator@example.com", now_ts=1010.0)
    await limiter.enforce("login", "127.0.0.1:creator@example.com", now_ts=1020.0)

    with pytest.raises(AppException) as exc:
        await limiter.enforce("login", "127.0.0.1:creator@example.com", now_ts=1030.0)
    assert exc.value.status_code == 429
    assert exc.value.code == "RATE_LIMITED"
    assert exc.value.details["retry_after_seconds"] >= 1

    # Window slides past t=1000 cleanly after t=1061
    await limiter.enforce("login", "127.0.0.1:creator@example.com", now_ts=1061.0)


@pytest.fixture()
async def auth_pg_engines() -> AsyncGenerator[tuple[AsyncEngine, AsyncEngine], None]:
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
    try:
        yield admin_eng, runtime_eng
    finally:
        await runtime_eng.dispose()
        await admin_eng.dispose()


def _build_platform_service(
    *,
    db: AsyncSession,
    email_sender: InMemoryEmailSender,
    private_pem: bytes,
    jwks: dict[str, Any],
    next_code_token: dict[str, str] | None = None,
    email_verification_required: bool = True,
) -> PlatformAuthService:
    settings = build_isolated_settings(
        app_env="test",
        email_verification_required=email_verification_required,
        google_client_id="cm-google-client-id",
        google_client_secret="cm-google-client-secret-value",
        google_redirect_uri="http://localhost:3000/api/v1/auth/google/callback",
    )

    def _mock_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/token" and next_code_token is not None:
            parsed = {k: v[0] for k, v in parse_qs(request.content.decode("utf-8")).items()}
            return httpx.Response(200, json={"id_token": next_code_token[parsed["code"]]})
        return httpx.Response(404)

    http_client = httpx.AsyncClient(transport=httpx.MockTransport(_mock_handler))
    google_client = GoogleOIDCClient(
        settings,
        http_client=http_client,
        jwks_provider=lambda _url: jwks,
    )
    return PlatformAuthService(
        db=db,
        settings=settings,
        password_service=PasswordService(FAST_TEST_ARGON2),
        token_service=VerificationTokenService(db),
        email_sender=email_sender,
        session_service=SessionService(db),
        google_client=google_client,
    )


async def test_email_signup_verification_login_and_password_reset_flow(
    auth_pg_engines: tuple[AsyncEngine, AsyncEngine],
) -> None:
    admin_eng, runtime_eng = auth_pg_engines
    admin_sf = async_sessionmaker(admin_eng, class_=AsyncSession, expire_on_commit=False)
    runtime_sf = async_sessionmaker(runtime_eng, class_=AsyncSession, expire_on_commit=False)

    private_pem, jwks = _generate_rsa_jwk_pair()
    email_sender = InMemoryEmailSender()
    suffix = uuid.uuid4().hex[:8]
    user_email = f"creator-{suffix}@example.com"
    pw_1 = "Initial-Creator-Pass-1!"
    pw_2 = "Rotated-Creator-Pass-2!"
    created_uid: uuid.UUID | None = None

    try:
        # 1. Signup assigns 'creator', hashes password, and sends hashed verification token
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                auth_svc = _build_platform_service(
                    db=rt_db, email_sender=email_sender, private_pem=private_pem, jwks=jwks
                )
                signup_res = await auth_svc.signup_email(
                    SignupRequest(email=user_email, password=pw_1, display_name="Maya")
                )
                created_uid = signup_res.user_id
                assert created_uid is not None
                assert len(email_sender.sent_messages) == 1
                verify_token = _extract_token_from_url(email_sender.sent_messages[0].action_url)

        # Verify DB stores Argon2id hash & SHA-256 verification token (never plaintext)
        async with admin_sf() as ad_db:
            usr = await ad_db.get(User, created_uid)
            assert usr is not None
            assert usr.password_hash is not None
            assert usr.password_hash.startswith("$argon2id$")
            assert pw_1 not in usr.password_hash
            assert usr.is_email_verified is False
            tok_row = (
                await ad_db.execute(
                    select(UserVerificationToken).where(
                        UserVerificationToken.user_id == created_uid
                    )
                )
            ).scalar_one()
            assert tok_row.token_hash == hash_verification_token(verify_token)
            assert tok_row.token_hash != verify_token

        # 2. Unverified account: wrong password -> 401 INVALID_CREDENTIALS; right password -> 403
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                auth_svc = _build_platform_service(
                    db=rt_db, email_sender=email_sender, private_pem=private_pem, jwks=jwks
                )
                with pytest.raises(AppException) as exc_bad_pw:
                    await auth_svc.login_email(
                        LoginRequest(email=user_email, password="WrongPass!99")
                    )
                assert exc_bad_pw.value.status_code == 401
                assert exc_bad_pw.value.code == "INVALID_CREDENTIALS"

                with pytest.raises(AppException) as exc_unver:
                    await auth_svc.login_email(LoginRequest(email=user_email, password=pw_1))
                assert exc_unver.value.status_code == 403
                assert exc_unver.value.code == "EMAIL_VERIFICATION_REQUIRED"

                # Unknown user returns identical 401 INVALID_CREDENTIALS
                with pytest.raises(AppException) as exc_unknown:
                    await auth_svc.login_email(
                        LoginRequest(email=f"nobody-{suffix}@example.com", password=pw_1)
                    )
                assert exc_unknown.value.status_code == 401
                assert exc_unknown.value.code == "INVALID_CREDENTIALS"

        # 3. Verify email atomically and fail replay
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                auth_svc = _build_platform_service(
                    db=rt_db, email_sender=email_sender, private_pem=private_pem, jwks=jwks
                )
                verified = await auth_svc.verify_email(VerifyEmailRequest(token=verify_token))
                assert verified.status == "consumed"
                assert verified.user_id == created_uid

        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                auth_svc = _build_platform_service(
                    db=rt_db, email_sender=email_sender, private_pem=private_pem, jwks=jwks
                )
                with pytest.raises(AppException) as exc_replay:
                    await auth_svc.verify_email(VerifyEmailRequest(token=verify_token))
                assert exc_replay.value.code == "INVALID_OR_EXPIRED_TOKEN"

                # Resend for already-verified user stays silent (anti-enumeration)
                resend = await auth_svc.resend_verification(
                    ResendVerificationRequest(email=user_email)
                )
                assert resend.status == "accepted"
                assert len(email_sender.sent_messages) == 1

        # 4. Verified login succeeds & creates session
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                auth_svc = _build_platform_service(
                    db=rt_db, email_sender=email_sender, private_pem=private_pem, jwks=jwks
                )
                login_ok = await auth_svc.login_email(LoginRequest(email=user_email, password=pw_1))
                assert login_ok.user_id == created_uid
                assert login_ok.role == "creator"
                assert len(login_ok.raw_refresh_token) >= 20

        # 5. Forgot password (unknown email silent, valid email sends reset token) + Reset + Replay
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                auth_svc = _build_platform_service(
                    db=rt_db, email_sender=email_sender, private_pem=private_pem, jwks=jwks
                )
                silent = await auth_svc.forgot_password(
                    ForgotPasswordRequest(email=f"missing-{suffix}@example.com")
                )
                assert silent.status == "accepted"
                assert len(email_sender.sent_messages) == 1

                req_reset = await auth_svc.forgot_password(ForgotPasswordRequest(email=user_email))
                assert req_reset.status == "accepted"
                assert len(email_sender.sent_messages) == 2
                reset_token = _extract_token_from_url(email_sender.sent_messages[1].action_url)

        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                auth_svc = _build_platform_service(
                    db=rt_db, email_sender=email_sender, private_pem=private_pem, jwks=jwks
                )
                reset_done = await auth_svc.reset_password(
                    ResetPasswordRequest(token=reset_token, new_password=pw_2)
                )
                assert reset_done.status == "consumed"

        # Reset replay fails, existing session was revoked, old pw fails, new pw succeeds
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                auth_svc = _build_platform_service(
                    db=rt_db, email_sender=email_sender, private_pem=private_pem, jwks=jwks
                )
                with pytest.raises(AppException) as exc_reset_replay:
                    await auth_svc.reset_password(
                        ResetPasswordRequest(token=reset_token, new_password="AnotherPass-3!")
                    )
                assert exc_reset_replay.value.code == "INVALID_OR_EXPIRED_TOKEN"

                with pytest.raises(AppException) as exc_old_pw:
                    await auth_svc.login_email(LoginRequest(email=user_email, password=pw_1))
                assert exc_old_pw.value.code == "INVALID_CREDENTIALS"

                new_login = await auth_svc.login_email(
                    LoginRequest(email=user_email, password=pw_2)
                )
                assert new_login.user_id == created_uid

        async with admin_sf() as ad_db:
            sessions = (
                await ad_db.execute(
                    select(UserSession).where(UserSession.user_id == created_uid)
                )
            ).scalars().all()
            revoked_reasons = {s.revoked_reason for s in sessions}
            assert "password_reset" in revoked_reasons
    finally:
        if created_uid is not None:
            async with admin_sf() as ad_db:
                async with ad_db.begin():
                    usr = await ad_db.get(User, created_uid)
                    if usr is not None:
                        await ad_db.delete(usr)


async def test_development_signup_auto_verifies_without_sending_email(
    auth_pg_engines: tuple[AsyncEngine, AsyncEngine],
) -> None:
    admin_eng, runtime_eng = auth_pg_engines
    admin_sf = async_sessionmaker(admin_eng, class_=AsyncSession, expire_on_commit=False)
    runtime_sf = async_sessionmaker(runtime_eng, class_=AsyncSession, expire_on_commit=False)
    private_pem, jwks = _generate_rsa_jwk_pair()
    email_sender = InMemoryEmailSender()
    suffix = uuid.uuid4().hex[:8]
    user_email = f"local-{suffix}@example.com"
    password = "Local-Development-Pass-23!"
    created_uid: uuid.UUID | None = None

    try:
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                auth_svc = _build_platform_service(
                    db=rt_db,
                    email_sender=email_sender,
                    private_pem=private_pem,
                    jwks=jwks,
                    email_verification_required=False,
                )
                signup = await auth_svc.signup_email(
                    SignupRequest(email=user_email, password=password)
                )
                created_uid = signup.user_id
                assert signup.email_delivered_externally is False
                assert signup.delivery_status is None
                assert signup.message.endswith("you can sign in.")
                assert email_sender.sent_messages == []

                login = await auth_svc.login_email(
                    LoginRequest(email=user_email, password=password)
                )
                assert login.user_id == created_uid
                assert login.is_email_verified is True

        async with admin_sf() as ad_db:
            user = await ad_db.get(User, created_uid)
            assert user is not None and user.is_email_verified is True
            token_rows = (
                await ad_db.execute(
                    select(UserVerificationToken).where(
                        UserVerificationToken.user_id == created_uid
                    )
                )
            ).scalars().all()
            assert len(token_rows) == 1
            assert token_rows[0].used_at is not None
    finally:
        if created_uid is not None:
            async with admin_sf() as ad_db:
                async with ad_db.begin():
                    user = await ad_db.get(User, created_uid)
                    if user is not None:
                        await ad_db.delete(user)


async def test_google_collision_safety_explicit_linking_admin_cli_and_meta_deauth(
    auth_pg_engines: tuple[AsyncEngine, AsyncEngine],
) -> None:
    admin_eng, runtime_eng = auth_pg_engines
    admin_sf = async_sessionmaker(admin_eng, class_=AsyncSession, expire_on_commit=False)
    runtime_sf = async_sessionmaker(runtime_eng, class_=AsyncSession, expire_on_commit=False)

    private_pem, jwks = _generate_rsa_jwk_pair()
    email_sender = InMemoryEmailSender()
    suffix = uuid.uuid4().hex[:8]

    unverified_email = f"unverified-{suffix}@gmail.com"
    verified_email = f"verified-{suffix}@gmail.com"
    fresh_google_email = f"fresh-google-{suffix}@gmail.com"
    admin_email = f"superadmin-{suffix}@creatormitra.com"
    user_pw = "Creator-Linking-Pass-99!"

    nonce_unver = "nonce-unver-" + suffix
    nonce_ver = "nonce-ver-" + suffix
    nonce_fresh = "nonce-fresh-" + suffix

    tok_unver = _sign_google_id_token(
        private_pem=private_pem,
        kid="google-test-kid-1",
        aud="cm-google-client-id",
        iss="https://accounts.google.com",
        sub=f"gsub-unver-{suffix}",
        email=unverified_email,
        email_verified=True,
        nonce=nonce_unver,
    )
    tok_ver = _sign_google_id_token(
        private_pem=private_pem,
        kid="google-test-kid-1",
        aud="cm-google-client-id",
        iss="https://accounts.google.com",
        sub=f"gsub-ver-{suffix}",
        email=verified_email,
        email_verified=True,
        nonce=nonce_ver,
    )
    tok_fresh = _sign_google_id_token(
        private_pem=private_pem,
        kid="google-test-kid-1",
        aud="cm-google-client-id",
        iss="https://accounts.google.com",
        sub=f"gsub-fresh-{suffix}",
        email=fresh_google_email,
        email_verified=True,
        nonce=nonce_fresh,
    )
    tok_mismatch = _sign_google_id_token(
        private_pem=private_pem,
        kid="google-test-kid-1",
        aud="cm-google-client-id",
        iss="https://accounts.google.com",
        sub=f"gsub-other-{suffix}",
        email=f"other-{suffix}@gmail.com",
        email_verified=True,
        nonce=None,
    )
    code_map = {
        "code_unver": tok_unver,
        "code_ver": tok_ver,
        "code_fresh": tok_fresh,
    }
    cleanup_ids: list[uuid.UUID] = []

    try:
        # 1. Seed unverified and verified email users
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                svc = _build_platform_service(
                    db=rt_db,
                    email_sender=email_sender,
                    private_pem=private_pem,
                    jwks=jwks,
                    next_code_token=code_map,
                )
                r1 = await svc.signup_email(SignupRequest(email=unverified_email, password=user_pw))
                r2 = await svc.signup_email(SignupRequest(email=verified_email, password=user_pw))
                assert r1.user_id is not None and r2.user_id is not None
                unver_uid, ver_uid = r1.user_id, r2.user_id
                cleanup_ids.extend([unver_uid, ver_uid])

                ver_tok = _extract_token_from_url(email_sender.sent_messages[1].action_url)
                await svc.verify_email(VerifyEmailRequest(token=ver_tok))

        # 2. Google collision on unverified email fails closed (409 ACCOUNT_LINKING_UNAVAILABLE)
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                svc = _build_platform_service(
                    db=rt_db,
                    email_sender=email_sender,
                    private_pem=private_pem,
                    jwks=jwks,
                    next_code_token=code_map,
                )
                with pytest.raises(AppException) as exc_coll_unver:
                    await svc.authenticate_google(
                        code="code_unver",
                        code_verifier="verifier-1",
                        expected_nonce=nonce_unver,
                    )
                assert exc_coll_unver.value.status_code == 409
                assert exc_coll_unver.value.code == "ACCOUNT_LINKING_UNAVAILABLE"

        # 3. Google collision on verified email returns 'link_required' without issuing session
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                svc = _build_platform_service(
                    db=rt_db,
                    email_sender=email_sender,
                    private_pem=private_pem,
                    jwks=jwks,
                    next_code_token=code_map,
                )
                coll_res = await svc.authenticate_google(
                    code="code_ver",
                    code_verifier="verifier-2",
                    expected_nonce=nonce_ver,
                )
                assert coll_res.status == "link_required"
                assert coll_res.user_id is None
                assert coll_res.raw_refresh_token is None

                # Wrong re-auth password or mismatched Google email fails linking
                with pytest.raises(AppException) as exc_bad_pw:
                    await svc.link_google_account(
                        authenticated_user_id=ver_uid,
                        payload=GoogleLinkConfirmRequest(
                            id_token=tok_ver, current_password="Wrong-Password!"
                        ),
                    )
                assert exc_bad_pw.value.code == "INVALID_CREDENTIALS"

                with pytest.raises(AppException) as exc_email_mis:
                    await svc.link_google_account(
                        authenticated_user_id=ver_uid,
                        payload=GoogleLinkConfirmRequest(
                            id_token=tok_mismatch, current_password=user_pw
                        ),
                    )
                assert exc_email_mis.value.code == "GOOGLE_LINK_EMAIL_MISMATCH"

                linked = await svc.link_google_account(
                    authenticated_user_id=ver_uid,
                    payload=GoogleLinkConfirmRequest(id_token=tok_ver, current_password=user_pw),
                )
                assert linked.status == "consumed"

        # Now Google login succeeds for the explicitly linked existing user!
        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                svc = _build_platform_service(
                    db=rt_db,
                    email_sender=email_sender,
                    private_pem=private_pem,
                    jwks=jwks,
                    next_code_token=code_map,
                )
                authed_linked = await svc.authenticate_google(
                    code="code_ver",
                    code_verifier="verifier-2b",
                    expected_nonce=nonce_ver,
                )
                assert authed_linked.status == "authenticated"
                assert authed_linked.user_id == ver_uid
                assert authed_linked.raw_refresh_token is not None

                # Fresh Google user provisions a new creator account
                provisioned = await svc.authenticate_google(
                    code="code_fresh",
                    code_verifier="verifier-3",
                    expected_nonce=nonce_fresh,
                )
                assert provisioned.status == "provisioned"
                assert provisioned.role == "creator"
                assert provisioned.user_id is not None
                fresh_uid = provisioned.user_id
                cleanup_ids.append(fresh_uid)

        # 4. Meta deauthorization revokes social account + tokens ONLY; platform session stays live
        ig_id = f"178419{suffix}"
        async with admin_sf() as ad_db:
            async with ad_db.begin():
                sa = SocialAccount(
                    owner_user_id=fresh_uid,
                    platform="instagram",
                    ig_user_id=ig_id,
                    username=f"meta_conn_{suffix}",
                    account_type="creator",
                    connection_status="connected",
                    granted_scopes=["instagram_business_basic"],
                )
                ad_db.add(sa)
                await ad_db.flush()
                ad_db.add(
                    OAuthToken(
                        social_account_id=sa.id,
                        encrypted_access_token="gAAAAAB_enc",
                        encryption_key_version="v1",
                        token_type="bearer",
                    )
                )

        async with runtime_sf() as rt_db:
            async with rt_db.begin():
                deauth_ok = (
                    await rt_db.execute(
                        text("SELECT public.handle_meta_deauthorize(:ig)"),
                        {"ig": ig_id},
                    )
                ).scalar_one()
                assert deauth_ok is True

        async with admin_sf() as ad_db:
            active_sessions = (
                await ad_db.execute(
                    select(UserSession).where(
                        UserSession.user_id == fresh_uid,
                        UserSession.revoked_at.is_(None),
                    )
                )
            ).scalars().all()
            assert len(active_sessions) == 1

        # 5. Controlled Super Admin bootstrap works once and fails closed on second attempt
        # Ensure test DB has no lingering admin before probing CLI helper
        async with admin_sf() as ad_db:
            async with ad_db.begin():
                await ad_db.execute(text("DELETE FROM public.user_roles WHERE role = 'admin'"))

        admin_uid = await bootstrap_super_admin_with_engine(
            engine=admin_eng,
            email=admin_email,
            password="Super-Admin-Bootstrap-99!",
            password_service=PasswordService(FAST_TEST_ARGON2),
        )
        cleanup_ids.append(admin_uid)

        with pytest.raises(AppException) as exc_second_admin:
            await bootstrap_super_admin_with_engine(
                engine=admin_eng,
                email=f"second-{suffix}@creatormitra.com",
                password="Second-Admin-Attempt-99!",
                password_service=PasswordService(FAST_TEST_ARGON2),
            )
        assert exc_second_admin.value.code == "ADMIN_ALREADY_EXISTS"
    finally:
        async with admin_sf() as ad_db:
            async with ad_db.begin():
                for uid in cleanup_ids:
                    usr = await ad_db.get(User, uid)
                    if usr is not None:
                        await ad_db.delete(usr)
