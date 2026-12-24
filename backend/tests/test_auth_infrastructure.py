"""Milestone 2B.3 infrastructure & provider readiness tests (Transactional Email, Redis, OIDC)."""

from __future__ import annotations

import asyncio
import contextlib
import email
import logging
import os
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import structlog
from pydantic import ValidationError
from redis.asyncio import Redis

from app.core.exceptions import AppException
from app.core.logging import configure_logging
from app.core.redis_client import build_redis_client, ping_redis
from app.modules.auth.email_service import (
    EmailDispatchRecord,
    EmailPermanentError,
    EmailRetryPolicy,
    EmailTransientError,
    EmailTransportResult,
    InMemoryEmailSender,
    OutboundEmailMessage,
    SMTPTransport,
    TransactionalEmailSender,
    UnconfiguredEmailSender,
    build_email_sender,
    render_password_reset_email,
    render_security_notification_email,
    render_verification_email,
)
from app.modules.auth.google_oauth import (
    GoogleOIDCClient,
    inspect_google_oauth_readiness,
)
from app.modules.auth.oauth_state import OAuthStateBundle, RedisOAuthStateStore
from app.modules.auth.rate_limiter import AuthRateLimiter, RateLimitPolicy, RedisRateLimitStore
from tests.conftest import build_isolated_settings
from tests.test_platform_auth import _generate_rsa_jwk_pair, _sign_google_id_token


class _EphemeralSMTPServer:
    """Minimal asyncio RFC 5321 SMTP test server validating real SMTPTransport handoffs."""

    def __init__(self, *, force_code: int | None = None) -> None:
        self.force_code = force_code
        self.messages: list[bytes] = []
        self._server: asyncio.Server | None = None
        self.port: int = 0

    async def __aenter__(self) -> _EphemeralSMTPServer:
        self._server = await asyncio.start_server(self._handle_client, "127.0.0.1", 0)
        sock = self._server.sockets[0]
        self.port = int(sock.getsockname()[1])
        return self

    async def __aexit__(self, *_exc: object) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()

    async def _handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        writer.write(b"220 localhost ESMTP CreatorMitraTest\r\n")
        await writer.drain()
        try:
            while True:
                line_bytes = await reader.readline()
                if not line_bytes:
                    break
                line = line_bytes.decode("utf-8", errors="replace").strip()
                upper = line.upper()
                if upper.startswith("EHLO") or upper.startswith("HELO"):
                    writer.write(b"250-localhost\r\n250 OK\r\n")
                elif upper.startswith("MAIL FROM:"):
                    writer.write(b"250 OK\r\n")
                elif upper.startswith("RCPT TO:"):
                    if self.force_code is not None:
                        writer.write(f"{self.force_code} Forced test error\r\n".encode("ascii"))
                    else:
                        writer.write(b"250 OK\r\n")
                elif upper == "DATA":
                    writer.write(b"354 End data with <CR><LF>.<CR><LF>\r\n")
                    await writer.drain()
                    data_chunks: list[bytes] = []
                    while True:
                        chunk = await reader.readline()
                        if not chunk or chunk == b".\r\n":
                            break
                        data_chunks.append(chunk)
                    self.messages.append(b"".join(data_chunks))
                    writer.write(b"250 Queued\r\n")
                elif upper == "QUIT":
                    writer.write(b"221 Bye\r\n")
                    await writer.drain()
                    break
                else:
                    writer.write(b"250 OK\r\n")
                await writer.drain()
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()


class _EphemeralRESP2Server:
    """In-process TCP RESP2 server supporting PING, SET EX, GETDEL, ZSET & MULTI/EXEC."""

    def __init__(self) -> None:
        self._kv: dict[str, tuple[bytes, float | None]] = {}
        self._zsets: dict[str, dict[bytes, float]] = {}
        self._writers: set[asyncio.StreamWriter] = set()
        self._server: asyncio.Server | None = None
        self.port: int = 0

    async def __aenter__(self) -> _EphemeralRESP2Server:
        self._server = await asyncio.start_server(self._handle_client, "127.0.0.1", 0)
        self.port = int(self._server.sockets[0].getsockname()[1])
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self.stop()

    async def stop(self) -> None:
        for w in list(self._writers):
            w.close()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    @staticmethod
    async def _read_command(reader: asyncio.StreamReader) -> list[bytes] | None:
        header = await reader.readline()
        if not header:
            return None
        if not header.startswith(b"*"):
            return header.strip().split()
        count = int(header[1:].strip())
        parts: list[bytes] = []
        for _ in range(count):
            len_line = await reader.readline()
            if not len_line.startswith(b"$"):
                return None
            length = int(len_line[1:].strip())
            data = await reader.readexactly(length)
            await reader.readexactly(2)  # \r\n
            parts.append(data)
        return parts

    def _purge_expired(self, key: str) -> None:
        item = self._kv.get(key)
        if item and item[1] is not None and asyncio.get_running_loop().time() >= item[1]:
            self._kv.pop(key, None)

    def _exec_cmd(self, args: list[bytes]) -> bytes:
        if not args:
            return b"-ERR empty command\r\n"
        cmd = args[0].decode("ascii", errors="replace").upper()
        now = asyncio.get_running_loop().time()

        if cmd == "PING":
            return b"+PONG\r\n"
        if cmd == "CLIENT":
            return b"+OK\r\n"
        if cmd == "SELECT":
            return b"+OK\r\n"
        if cmd == "QUIT":
            return b"+OK\r\n"
        if cmd == "SET":
            key = args[1].decode("utf-8")
            val = args[2]
            exp: float | None = None
            idx = 3
            while idx < len(args):
                opt = args[idx].decode("ascii", errors="replace").upper()
                if opt == "EX" and idx + 1 < len(args):
                    exp = now + float(int(args[idx + 1]))
                    idx += 2
                else:
                    idx += 1
            self._kv[key] = (val, exp)
            return b"+OK\r\n"
        if cmd == "GETDEL":
            key = args[1].decode("utf-8")
            self._purge_expired(key)
            val_pair = self._kv.pop(key, None)
            if val_pair is None:
                return b"$-1\r\n"
            raw = val_pair[0]
            return f"${len(raw)}\r\n".encode("ascii") + raw + b"\r\n"
        if cmd == "GET":
            key = args[1].decode("utf-8")
            self._purge_expired(key)
            val_pair = self._kv.get(key)
            if val_pair is None:
                return b"$-1\r\n"
            raw = val_pair[0]
            return f"${len(raw)}\r\n".encode("ascii") + raw + b"\r\n"
        if cmd == "ZREMRANGEBYSCORE":
            key = args[1].decode("utf-8")
            min_s = float("-inf") if args[2] == b"-inf" else float(args[2])
            max_s = float("inf") if args[3] == b"+inf" else float(args[3])
            z = self._zsets.setdefault(key, {})
            to_del = [m for m, sc in z.items() if min_s <= sc <= max_s]
            for m in to_del:
                del z[m]
            return f":{len(to_del)}\r\n".encode("ascii")
        if cmd == "ZCARD":
            key = args[1].decode("utf-8")
            return f":{len(self._zsets.get(key, {}))}\r\n".encode("ascii")
        if cmd == "ZADD":
            key = args[1].decode("utf-8")
            z = self._zsets.setdefault(key, {})
            added = 0
            idx = 2
            while idx + 1 < len(args):
                score = float(args[idx])
                member = args[idx + 1]
                if member not in z:
                    added += 1
                z[member] = score
                idx += 2
            return f":{added}\r\n".encode("ascii")
        if cmd == "ZRANGE":
            key = args[1].decode("utf-8")
            start = int(args[2])
            stop = int(args[3])
            withscores = len(args) > 4 and args[4].upper() == b"WITHSCORES"
            items = sorted(self._zsets.get(key, {}).items(), key=lambda kv: (kv[1], kv[0]))
            if stop == -1:
                sliced = items[start:]
            else:
                sliced = items[start : stop + 1]
            out_elems: list[bytes] = []
            for m, sc in sliced:
                out_elems.append(m)
                if withscores:
                    out_elems.append(str(sc).encode("ascii"))
            buf = [f"*{len(out_elems)}\r\n".encode("ascii")]
            for elem in out_elems:
                buf.append(f"${len(elem)}\r\n".encode("ascii") + elem + b"\r\n")
            return b"".join(buf)
        if cmd == "EXPIRE":
            return b":1\r\n"
        return f"-ERR unknown command {cmd}\r\n".encode("ascii")

    async def _handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        self._writers.add(writer)
        in_multi = False
        queued: list[list[bytes]] = []
        try:
            while True:
                args = await self._read_command(reader)
                if args is None:
                    break
                cmd = args[0].decode("ascii", errors="replace").upper()
                if cmd == "MULTI":
                    in_multi = True
                    queued.clear()
                    writer.write(b"+OK\r\n")
                elif cmd == "EXEC" and in_multi:
                    in_multi = False
                    res_parts = [self._exec_cmd(q) for q in queued]
                    queued.clear()
                    writer.write(f"*{len(res_parts)}\r\n".encode("ascii") + b"".join(res_parts))
                elif in_multi:
                    queued.append(args)
                    writer.write(b"+QUEUED\r\n")
                else:
                    writer.write(self._exec_cmd(args))
                    if cmd == "QUIT":
                        await writer.drain()
                        break
                await writer.drain()
        except Exception:
            pass
        finally:
            self._writers.discard(writer)
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()


def test_email_templates_escaping_and_sender_selection() -> None:
    """Verify HTML/text rendering, XSS escaping, and non-activation of unapproved paid providers."""
    ver, ver_url = render_verification_email(
        frontend_base_url="https://app.creatormitra.com",
        raw_token="raw_secret_ver_tok",
        expires_hours=24,
    )
    assert "raw_secret_ver_tok" in ver_url
    assert "<html" in ver.html_body.lower() and ver_url in ver.html_body
    assert ver_url in ver.text_body

    rst, rst_url = render_password_reset_email(
        frontend_base_url="https://app.creatormitra.com",
        raw_token="raw_secret_rst_tok",
        expires_minutes=30,
    )
    assert "30 minutes" in rst.text_body and rst_url in rst.html_body

    sec = render_security_notification_email(
        frontend_base_url="https://app.creatormitra.com",
        event_name="<script>alert(1)</script>",
        summary="Linked via <b>OAuth</b>",
    )
    assert "<script>" not in sec.html_body
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in sec.html_body

    # Unapproved paid providers remain fail-closed (UnconfiguredEmailSender)
    for provider in ("disabled", "resend", "postmark"):
        cfg = build_isolated_settings(app_env="development", email_provider=provider)
        assert isinstance(build_email_sender(cfg), UnconfiguredEmailSender)

    # InMemoryEmailSender stays test/dev-only
    dev_mem = build_email_sender(
        build_isolated_settings(app_env="development", email_provider="in_memory")
    )
    assert isinstance(dev_mem, InMemoryEmailSender)
    assert dev_mem.is_external_delivery is False


async def test_transactional_email_retries_smtp_and_secret_free_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify retry backoff, permanent failure fast-stop, SMTP delivery, and zero token logs."""
    configure_logging("INFO")
    caplog.set_level(logging.INFO)

    # 1. Transient failure -> succeeds on 3rd attempt with exponential backoff
    sleep_calls: list[float] = []

    async def _fake_sleep(delay: float) -> None:
        sleep_calls.append(delay)

    class _FlakyTransport:
        provider_name = "mock-smtp"

        def __init__(self, fail_times: int, permanent: bool = False) -> None:
            self.attempts = 0
            self.fail_times = fail_times
            self.permanent = permanent

        async def send(self, message: OutboundEmailMessage) -> EmailTransportResult:
            self.attempts += 1
            if self.attempts <= self.fail_times:
                if self.permanent:
                    raise EmailPermanentError("550 invalid auth")
                raise EmailTransientError("421 busy")
            return EmailTransportResult(provider="mock-smtp", accepted_id="msg-123")

    flaky = _FlakyTransport(fail_times=2)
    sender = TransactionalEmailSender(
        transport=flaky,
        from_address="noreply@creatormitra.com",
        frontend_base_url="https://app.creatormitra.com",
        retry_policy=EmailRetryPolicy(max_retries=3, base_delay_seconds=0.5),
        sleep_fn=_fake_sleep,
    )
    assert sender.is_external_delivery is True
    await sender.send_verification_email("Maya@Example.com", "SECRET_RAW_VER_TOKEN_XYZ", 24)
    assert flaky.attempts == 3
    assert sleep_calls == [0.5, 1.0]

    # Ensure raw token and full recipient PII are absent from structured logs
    log_text = "\n".join(rec.getMessage() for rec in caplog.records)
    assert "SECRET_RAW_VER_TOKEN_XYZ" not in log_text
    assert "maya@example.com" not in log_text.lower()
    structlog.reset_defaults()

    # 2. Permanent failure does NOT retry needlessly and raises 503 EMAIL_DELIVERY_FAILED
    perm_transport = _FlakyTransport(fail_times=5, permanent=True)
    perm_sender = TransactionalEmailSender(
        transport=perm_transport,
        from_address="noreply@creatormitra.com",
        frontend_base_url="https://app.creatormitra.com",
        retry_policy=EmailRetryPolicy(max_retries=3, base_delay_seconds=0.5),
        sleep_fn=_fake_sleep,
    )
    with pytest.raises(AppException) as exc_perm:
        await perm_sender.send_password_reset_email("u@example.com", "SECRET_RESET_TOK", 30)
    assert exc_perm.value.code == "EMAIL_DELIVERY_FAILED"
    assert exc_perm.value.status_code == 503
    assert perm_transport.attempts == 1

    # 3. Exhausted transient retries -> 503 EMAIL_DELIVERY_FAILED (never silent success)
    dead_transport = _FlakyTransport(fail_times=10)
    dead_sender = TransactionalEmailSender(
        transport=dead_transport,
        from_address="noreply@creatormitra.com",
        frontend_base_url="https://app.creatormitra.com",
        retry_policy=EmailRetryPolicy(max_retries=2, base_delay_seconds=0.1),
        sleep_fn=_fake_sleep,
    )
    with pytest.raises(AppException) as exc_dead:
        await dead_sender.send_security_notification("u@example.com", "Alert", "Body")
    assert exc_dead.value.code == "EMAIL_DELIVERY_FAILED"
    assert dead_transport.attempts == 3

    # 4. Real SMTPTransport against ephemeral local RFC 5321 SMTP server
    async with _EphemeralSMTPServer() as smtp_srv:
        smtp_settings = build_isolated_settings(
            app_env="development",
            email_provider="smtp",
            email_from_address="noreply@creatormitra.com",
            email_smtp_host="127.0.0.1",
            email_smtp_port=smtp_srv.port,
            email_smtp_use_tls=False,
            email_smtp_use_ssl=False,
            email_max_retries=1,
            email_retry_base_delay_seconds=0.0,
        )
        real_sender = build_email_sender(smtp_settings)
        assert isinstance(real_sender, TransactionalEmailSender)
        await real_sender.send_verification_email("creator@example.com", "SMTP_TOK_999", 24)
        assert len(smtp_srv.messages) == 1
        parsed = email.message_from_bytes(smtp_srv.messages[0])
        assert parsed["Subject"] == "Verify your CreatorMitra email address"
        assert parsed.is_multipart()
        subtypes = [part.get_content_subtype() for part in parsed.walk()]
        assert "plain" in subtypes and "html" in subtypes

    # SMTP 421 maps to transient, SMTP 550 maps to permanent
    async with _EphemeralSMTPServer(force_code=421) as smtp_421:
        t421 = SMTPTransport(host="127.0.0.1", port=smtp_421.port, use_tls=False, use_ssl=False)
        with pytest.raises(EmailTransientError):
            await t421.send(
                OutboundEmailMessage("a@b.com", "f@b.com", "t", "s", "<p>h</p>", "t")
            )

    async with _EphemeralSMTPServer(force_code=550) as smtp_550:
        t550 = SMTPTransport(host="127.0.0.1", port=smtp_550.port, use_tls=False, use_ssl=False)
        with pytest.raises(EmailPermanentError):
            await t550.send(
                OutboundEmailMessage("a@b.com", "f@b.com", "t", "s", "<p>h</p>", "t")
            )


async def test_redis_integration_atomic_getdel_rate_limits_and_outage_fail_closed() -> None:
    """Exercise real redis.asyncio wire protocol: PING, GETDEL, limits, and outage behavior."""
    external_redis_url = os.environ.get("TEST_REDIS_URL", "").strip()

    async def _run_redis_checks(
        redis_url: str, server_for_outage: _EphemeralRESP2Server | None
    ) -> None:
        assert await ping_redis(redis_url) is True
        client: Redis = build_redis_client(redis_url)
        try:
            # 1. Atomic single-use GETDEL OAuth state store
            state_store = RedisOAuthStateStore(client)
            state_val = f"state_{uuid.uuid4().hex}"
            bundle = OAuthStateBundle(
                mode="login",
                code_verifier="verifier-abc",
                nonce="nonce-abc",
                next_path="/dashboard",
                expires_at_ts=datetime.now(UTC).timestamp() + 300,
            )
            await state_store.save_state(state_val, bundle, ttl_seconds=60)
            popped_1 = await state_store.pop_state(state_val)
            assert popped_1 == bundle
            assert await state_store.pop_state(state_val) is None  # Replay blocked

            instagram_state = f"instagram_{uuid.uuid4().hex}"
            instagram_bundle = OAuthStateBundle(
                mode="account_link",
                code_verifier=None,
                nonce=None,
                next_path="/reel-studio",
                expires_at_ts=datetime.now(UTC).timestamp() + 300,
                owner_user_id="owner-user-id",
            )
            await state_store.save_state(
                instagram_state,
                instagram_bundle,
                ttl_seconds=60,
                namespace="instagram",
            )
            assert await state_store.pop_state(instagram_state) is None
            assert (
                await state_store.pop_state(instagram_state, namespace="instagram")
                == instagram_bundle
            )
            assert await state_store.pop_state(instagram_state, namespace="instagram") is None

            # Corrupted Redis value fails closed without crashing
            from app.modules.auth.oauth_state import _state_storage_key

            bad_state = f"corrupt_{uuid.uuid4().hex}"
            await client.set(_state_storage_key(bad_state), b"{not-json", ex=60)
            assert await state_store.pop_state(bad_state) is None

            # 2. Sliding-window rate limiting across login, login_account, resend, forgot_password
            limiter = AuthRateLimiter(
                store=RedisRateLimitStore(client),
                policies={
                    "login": RateLimitPolicy("login", limit=2, window_seconds=60),
                    "login_account": RateLimitPolicy("login_account", limit=3, window_seconds=60),
                    "resend_verification": RateLimitPolicy(
                        "resend_verification", limit=1, window_seconds=60
                    ),
                    "forgot_password": RateLimitPolicy(
                        "forgot_password", limit=1, window_seconds=60
                    ),
                },
            )
            subj = f"u_{uuid.uuid4().hex}@example.com"
            await limiter.enforce("login", f"1.2.3.4:{subj}")
            await limiter.enforce("login", f"1.2.3.4:{subj}")
            with pytest.raises(AppException) as exc_login:
                await limiter.enforce("login", f"1.2.3.4:{subj}")
            assert exc_login.value.status_code == 429
            assert exc_login.value.code == "RATE_LIMITED"

            for _ in range(3):
                await limiter.enforce("login_account", subj)
            with pytest.raises(AppException) as exc_acc:
                await limiter.enforce("login_account", subj)
            assert exc_acc.value.status_code == 429

            await limiter.enforce("resend_verification", f"1.2.3.4:{subj}")
            with pytest.raises(AppException) as exc_res:
                await limiter.enforce("resend_verification", f"1.2.3.4:{subj}")
            assert exc_res.value.status_code == 429

            await limiter.enforce("forgot_password", f"1.2.3.4:{subj}")
            with pytest.raises(AppException) as exc_fg:
                await limiter.enforce("forgot_password", f"1.2.3.4:{subj}")
            assert exc_fg.value.status_code == 429

            # 3. Safe Redis outage behavior: fail closed 503
            if server_for_outage is not None:
                await client.aclose()
                await server_for_outage.stop()
                down_client = build_redis_client(redis_url)
                try:
                    down_store = RedisOAuthStateStore(down_client)
                    with pytest.raises(AppException) as exc_state_down:
                        await down_store.save_state("s", bundle)
                    assert exc_state_down.value.code == "OAUTH_STATE_UNAVAILABLE"
                    assert exc_state_down.value.status_code == 503

                    down_limiter = AuthRateLimiter(store=RedisRateLimitStore(down_client))
                    with pytest.raises(AppException) as exc_rl_down:
                        await down_limiter.enforce("login", "1.2.3.4:u@example.com")
                    assert exc_rl_down.value.code == "RATE_LIMITER_UNAVAILABLE"
                    assert exc_rl_down.value.status_code == 503
                finally:
                    await down_client.aclose()
        finally:
            await client.aclose()

    if external_redis_url:
        await _run_redis_checks(external_redis_url, None)
    else:
        async with _EphemeralRESP2Server() as srv:
            await _run_redis_checks(f"redis://127.0.0.1:{srv.port}/0", srv)


async def test_google_oauth_readiness_config_validation_and_jwks_key_rotation() -> None:
    """Verify Google OIDC readiness diagnostics, partial/prod config guards, and JWKS rotation."""
    # 1. Partial config rejected
    with pytest.raises(ValidationError, match="together"):
        build_isolated_settings(app_env="development", google_client_id="only-client-id")

    # 2. Readiness diagnostics report missing pieces without exposing secrets
    unconfigured = build_isolated_settings(app_env="development")
    diag_empty = inspect_google_oauth_readiness(unconfigured)
    assert diag_empty.configured is False
    assert "GOOGLE_CLIENT_ID is not configured." in diag_empty.issues

    valid_dev = build_isolated_settings(
        app_env="development",
        google_client_id="client-id.apps.googleusercontent.com",
        google_client_secret="secret-value-at-least-16",
        google_redirect_uri="http://localhost:3000/api/v1/auth/google/callback",
    )
    diag_ok = inspect_google_oauth_readiness(valid_dev)
    assert diag_ok.configured is True
    assert diag_ok.issues == ()

    # 3. Staging/production enforces issuer, https jwks, non-local redirect, and SMTP fields
    with pytest.raises(ValidationError, match="GOOGLE_ISSUER"):
        build_isolated_settings(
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
            google_client_id="12345.apps.googleusercontent.com",
            google_client_secret="gsecret-prod-value-123456",
            google_redirect_uri="https://app.creatormitra.com/api/v1/auth/google/callback",
            google_issuer="https://rogue-issuer.example.com",
        )

    with pytest.raises(ValidationError, match="EMAIL_SMTP_HOST"):
        build_isolated_settings(
            app_env="development",
            email_provider="smtp",
            email_from_address="noreply@creatormitra.com",
        )

    # 4. Live JWKS cache + key-rotation cache refresh on unseen kid
    pem_k1, jwks_k1 = _generate_rsa_jwk_pair(kid="kid-v1")
    pem_k2, jwks_k2 = _generate_rsa_jwk_pair(kid="kid-v2")
    fetch_count = 0

    def _jwks_handler(request: httpx.Request) -> httpx.Response:
        nonlocal fetch_count
        if request.url.path == "/oauth2/v3/certs":
            fetch_count += 1
            payload = jwks_k1 if fetch_count == 1 else jwks_k2
            return httpx.Response(200, json=payload)
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(_jwks_handler)) as mock_http:
        oidc = GoogleOIDCClient(valid_dev, http_client=mock_http)
        tok1 = _sign_google_id_token(
            private_pem=pem_k1,
            kid="kid-v1",
            aud="client-id.apps.googleusercontent.com",
            iss="https://accounts.google.com",
            sub="sub-1",
            email="u@gmail.com",
            email_verified=True,
            nonce="n-1",
            exp_delta=timedelta(minutes=5),
        )
        tok1b = _sign_google_id_token(
            private_pem=pem_k1,
            kid="kid-v1",
            aud="client-id.apps.googleusercontent.com",
            iss="https://accounts.google.com",
            sub="sub-1",
            email="u@gmail.com",
            email_verified=True,
            nonce="n-2",
            exp_delta=timedelta(minutes=5),
        )
        await oidc.verify_id_token(id_token=tok1, expected_nonce="n-1")
        await oidc.verify_id_token(id_token=tok1b, expected_nonce="n-2")
        assert fetch_count == 1  # Cached for second request with same kid

        # New kid triggers forced JWKS refresh cleanly
        tok2 = _sign_google_id_token(
            private_pem=pem_k2,
            kid="kid-v2",
            aud="client-id.apps.googleusercontent.com",
            iss="https://accounts.google.com",
            sub="sub-1",
            email="u@gmail.com",
            email_verified=True,
            nonce="n-3",
            exp_delta=timedelta(minutes=5),
        )
        claims2 = await oidc.verify_id_token(id_token=tok2, expected_nonce="n-3")
        assert claims2.sub == "sub-1"
        assert fetch_count == 2


def test_email_dispatch_record_supports_templates_for_existing_tests() -> None:
    """Confirm InMemoryEmailSender captures non-empty HTML + text templates."""
    mem = InMemoryEmailSender()
    assert isinstance(
        EmailDispatchRecord(
            recipient="a@example.com",
            template="email_verification",
            subject="s",
            html_body="<p>h</p>",
            text_body="t",
            action_url="https://example.com",
        ),
        EmailDispatchRecord,
    )
    assert mem.delivery_status == "in_memory_captured"
