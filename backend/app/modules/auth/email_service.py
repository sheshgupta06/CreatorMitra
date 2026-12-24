"""Transactional email abstraction with HTML/text templates, retries, and fail-closed safety."""

from __future__ import annotations

import asyncio
import hashlib
import html
import smtplib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Literal, Protocol
from urllib.parse import quote

from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.logging import get_logger

logger = get_logger(__name__)

DeliveryStatus = Literal["external_dispatched", "in_memory_captured"]


@dataclass(frozen=True)
class RenderedEmail:
    """Rendered transactional email holding both sanitized HTML and plain-text bodies."""

    template: str
    subject: str
    html_body: str
    text_body: str


@dataclass(frozen=True)
class EmailDispatchRecord:
    """In-memory captured outbound email record for local tests without real SMTP/API."""

    recipient: str
    template: str
    subject: str
    html_body: str
    text_body: str
    action_url: str | None = None


@dataclass(frozen=True)
class OutboundEmailMessage:
    """Normalized outbound message passed to concrete transactional email transports."""

    recipient: str
    from_address: str
    template: str
    subject: str
    html_body: str
    text_body: str


@dataclass(frozen=True)
class EmailTransportResult:
    """Confirmed provider acceptance metadata after successful network handoff."""

    provider: str
    accepted_id: str | None = None


@dataclass(frozen=True)
class EmailRetryPolicy:
    """Bounded exponential-backoff retry configuration for transient transport failures."""

    max_retries: int = 3
    base_delay_seconds: float = 0.5
    max_delay_seconds: float = 8.0


class EmailTransportError(Exception):
    """Base error raised by email transports."""


class EmailTransientError(EmailTransportError):
    """Retryable transient network/timeout/4xx SMTP error."""


class EmailPermanentError(EmailTransportError):
    """Non-retryable configuration, authentication, or permanent 5xx error."""


class EmailTransport(Protocol):
    """Transport boundary for sending rendered transactional emails."""

    @property
    def provider_name(self) -> str:
        """Identifier of the configured transport provider."""

    async def send(self, message: OutboundEmailMessage) -> EmailTransportResult:
        """Attempt one transport delivery and return provider acceptance metadata."""


def _recipient_log_meta(recipient: str) -> tuple[str, str]:
    cleaned = recipient.strip().lower()
    domain = cleaned.rsplit("@", 1)[-1] if "@" in cleaned else "unknown"
    digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:12]
    return domain, digest


def render_verification_email(
    *, frontend_base_url: str, raw_token: str, expires_hours: int
) -> tuple[RenderedEmail, str]:
    """Render HTML and plain-text account verification email without logging raw_token."""
    action_url = f"{frontend_base_url.rstrip('/')}/verify-email?token={quote(raw_token, safe='')}"
    safe_url = html.escape(action_url, quote=True)
    subject = "Verify your CreatorMitra email address"
    text_body = (
        "Welcome to CreatorMitra.\n\n"
        f"Verify your email address within {expires_hours} hours using the link below:\n"
        f"{action_url}\n\n"
        "If you did not create a CreatorMitra account, you can safely ignore this message."
    )
    html_body = (
        "<!doctype html><html><body style=\"font-family:Inter,Arial,sans-serif;color:#0f172a;\">"
        "<h2>Verify your CreatorMitra email</h2>"
        f"<p>Complete registration within <strong>{expires_hours} hours</strong> by confirming "
        "your email address:</p>"
        f"<p><a href=\"{safe_url}\" style=\"display:inline-block;padding:10px 18px;"
        "background:#833ab4;color:#ffffff;text-decoration:none;border-radius:6px;\">"
        "Verify Email Address</a></p>"
        f"<p style=\"font-size:12px;color:#475569;\">Or copy this link: {safe_url}</p>"
        "<p style=\"font-size:12px;color:#64748b;\">If you did not request this, ignore it.</p>"
        "</body></html>"
    )
    return RenderedEmail("email_verification", subject, html_body, text_body), action_url


def render_password_reset_email(
    *, frontend_base_url: str, raw_token: str, expires_minutes: int
) -> tuple[RenderedEmail, str]:
    """Render HTML and plain-text password reset email without logging raw_token."""
    action_url = f"{frontend_base_url.rstrip('/')}/reset-password?token={quote(raw_token, safe='')}"
    safe_url = html.escape(action_url, quote=True)
    subject = "Reset your CreatorMitra password"
    text_body = (
        "We received a request to reset your CreatorMitra password.\n\n"
        f"This single-use link expires in {expires_minutes} minutes:\n"
        f"{action_url}\n\n"
        "If you did not request a password reset, ignore this email and check your security."
    )
    html_body = (
        "<!doctype html><html><body style=\"font-family:Inter,Arial,sans-serif;color:#0f172a;\">"
        "<h2>Reset your CreatorMitra password</h2>"
        f"<p>Use this single-use link within <strong>{expires_minutes} minutes</strong>:</p>"
        f"<p><a href=\"{safe_url}\" style=\"display:inline-block;padding:10px 18px;"
        "background:#e1306c;color:#ffffff;text-decoration:none;border-radius:6px;\">"
        "Reset Password</a></p>"
        f"<p style=\"font-size:12px;color:#475569;\">Or copy this link: {safe_url}</p>"
        "<p style=\"font-size:12px;color:#64748b;\">If you did not request this, no change "
        "was made to your password.</p>"
        "</body></html>"
    )
    return RenderedEmail("password_reset", subject, html_body, text_body), action_url


def render_security_notification_email(
    *, frontend_base_url: str, event_name: str, summary: str
) -> RenderedEmail:
    """Render HTML and plain-text account security alert notification."""
    safe_event = html.escape(event_name.strip())
    safe_summary = html.escape(summary.strip())
    settings_url = f"{frontend_base_url.rstrip('/')}/settings/security"
    safe_settings_url = html.escape(settings_url, quote=True)
    subject = f"CreatorMitra Security Alert: {event_name.strip()}"
    text_body = (
        f"CreatorMitra Security Notice — {event_name.strip()}\n\n"
        f"{summary.strip()}\n\n"
        f"If this was not you, review your account immediately at: {settings_url}"
    )
    html_body = (
        "<!doctype html><html><body style=\"font-family:Inter,Arial,sans-serif;color:#0f172a;\">"
        f"<h2>Security Notice: {safe_event}</h2>"
        f"<p>{safe_summary}</p>"
        "<p style=\"font-size:12px;color:#64748b;\">If you do not recognize this activity, "
        f"review your account security immediately at <a href=\"{safe_settings_url}\">"
        f"{safe_settings_url}</a>.</p>"
        "</body></html>"
    )
    return RenderedEmail("security_notification", subject, html_body, text_body)


class SMTPTransport:
    """Standard-library SMTP/STARTTLS/SSL transactional email transport."""

    def __init__(
        self,
        *,
        host: str,
        port: int = 587,
        username: str | None = None,
        password: str | None = None,
        use_tls: bool = True,
        use_ssl: bool = False,
        timeout_seconds: float = 10.0,
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._use_tls = use_tls
        self._use_ssl = use_ssl
        self._timeout = timeout_seconds

    @property
    def provider_name(self) -> str:
        return "smtp"

    def _send_sync(self, message: OutboundEmailMessage) -> EmailTransportResult:
        msg = EmailMessage()
        msg["Subject"] = message.subject
        msg["From"] = message.from_address
        msg["To"] = message.recipient
        msg.set_content(message.text_body)
        msg.add_alternative(message.html_body, subtype="html")

        try:
            smtp_cls = smtplib.SMTP_SSL if self._use_ssl else smtplib.SMTP
            with smtp_cls(self._host, self._port, timeout=self._timeout) as conn:
                conn.ehlo()
                if self._use_tls and not self._use_ssl:
                    conn.starttls()
                    conn.ehlo()
                if self._username and self._password:
                    conn.login(self._username, self._password)
                refused = conn.send_message(msg)
                if refused:
                    raise EmailPermanentError("SMTP server refused target recipient.")
        except smtplib.SMTPAuthenticationError as exc:
            raise EmailPermanentError("SMTP authentication failed.") from exc
        except smtplib.SMTPRecipientsRefused as exc:
            codes = [code for code, _msg in exc.recipients.values()]
            if codes and all(400 <= code < 500 for code in codes):
                raise EmailTransientError(f"SMTP transient recipient error {codes[0]}.") from exc
            raise EmailPermanentError("SMTP server refused target recipient.") from exc
        except smtplib.SMTPResponseException as exc:
            if 400 <= exc.smtp_code < 500:
                raise EmailTransientError(f"SMTP transient status {exc.smtp_code}.") from exc
            raise EmailPermanentError(f"SMTP permanent status {exc.smtp_code}.") from exc
        except (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError) as exc:
            raise EmailTransientError(f"SMTP transport error: {type(exc).__name__}") from exc
        except smtplib.SMTPException as exc:
            raise EmailPermanentError(f"SMTP protocol error: {type(exc).__name__}") from exc
        except (TimeoutError, OSError) as exc:
            raise EmailTransientError(f"SMTP transport error: {type(exc).__name__}") from exc

        return EmailTransportResult(provider="smtp", accepted_id="smtp-accepted")

    async def send(self, message: OutboundEmailMessage) -> EmailTransportResult:
        return await asyncio.to_thread(self._send_sync, message)


class EmailSender(Protocol):
    """Protocol implemented by verification, reset, and security notification dispatchers."""

    @property
    def is_external_delivery(self) -> bool:
        """Return True only when messages are handed off to a real external provider."""

    @property
    def delivery_status(self) -> DeliveryStatus:
        """Report honest delivery classification without faking external delivery."""

    def ensure_available(self) -> None:
        """Fail closed upfront when email delivery is unconfigured."""

    async def send_verification_email(
        self, recipient: str, raw_token: str, expires_hours: int
    ) -> None:
        """Dispatch an email-verification message without logging the raw token."""

    async def send_password_reset_email(
        self, recipient: str, raw_token: str, expires_minutes: int
    ) -> None:
        """Dispatch a password-reset message without logging the raw token."""

    async def send_security_notification(
        self, recipient: str, event_name: str, summary: str
    ) -> None:
        """Dispatch a non-token account security notification email."""


class InMemoryEmailSender:
    """Deterministic in-memory email sender used strictly in dev/test environments."""

    def __init__(self, frontend_base_url: str = "http://localhost:3000") -> None:
        self._frontend_base_url = frontend_base_url.rstrip("/")
        self.sent_messages: list[EmailDispatchRecord] = []

    @property
    def is_external_delivery(self) -> bool:
        return False

    @property
    def delivery_status(self) -> DeliveryStatus:
        return "in_memory_captured"

    def ensure_available(self) -> None:
        return None

    async def send_verification_email(
        self, recipient: str, raw_token: str, expires_hours: int
    ) -> None:
        rendered, action_url = render_verification_email(
            frontend_base_url=self._frontend_base_url,
            raw_token=raw_token,
            expires_hours=expires_hours,
        )
        self.sent_messages.append(
            EmailDispatchRecord(
                recipient=recipient,
                template=rendered.template,
                subject=rendered.subject,
                html_body=rendered.html_body,
                text_body=rendered.text_body,
                action_url=action_url,
            )
        )
        logger.info(
            "email_verification_captured_in_memory",
            provider="in_memory",
            expires_hours=expires_hours,
        )

    async def send_password_reset_email(
        self, recipient: str, raw_token: str, expires_minutes: int
    ) -> None:
        rendered, action_url = render_password_reset_email(
            frontend_base_url=self._frontend_base_url,
            raw_token=raw_token,
            expires_minutes=expires_minutes,
        )
        self.sent_messages.append(
            EmailDispatchRecord(
                recipient=recipient,
                template=rendered.template,
                subject=rendered.subject,
                html_body=rendered.html_body,
                text_body=rendered.text_body,
                action_url=action_url,
            )
        )
        logger.info(
            "password_reset_captured_in_memory",
            provider="in_memory",
            expires_minutes=expires_minutes,
        )

    async def send_security_notification(
        self, recipient: str, event_name: str, summary: str
    ) -> None:
        rendered = render_security_notification_email(
            frontend_base_url=self._frontend_base_url,
            event_name=event_name,
            summary=summary,
        )
        self.sent_messages.append(
            EmailDispatchRecord(
                recipient=recipient,
                template=rendered.template,
                subject=rendered.subject,
                html_body=rendered.html_body,
                text_body=rendered.text_body,
                action_url=None,
            )
        )
        logger.info(
            "security_notification_captured_in_memory",
            provider="in_memory",
            template=rendered.template,
        )


class TransactionalEmailSender:
    """Retry-capable transactional email dispatcher with fail-closed error handling."""

    def __init__(
        self,
        *,
        transport: EmailTransport,
        from_address: str,
        frontend_base_url: str,
        retry_policy: EmailRetryPolicy | None = None,
        sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._transport = transport
        self._from_address = from_address.strip()
        self._frontend_base_url = frontend_base_url.rstrip("/")
        self._retry = retry_policy or EmailRetryPolicy()
        self._sleep = sleep_fn

    @property
    def is_external_delivery(self) -> bool:
        return True

    @property
    def delivery_status(self) -> DeliveryStatus:
        return "external_dispatched"

    def ensure_available(self) -> None:
        if not self._from_address:
            raise AppException(
                code="EMAIL_DELIVERY_UNAVAILABLE",
                message="Email delivery is not configured on this server.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                details={"provider": self._transport.provider_name},
            )

    async def _dispatch_with_retries(
        self, *, recipient: str, rendered: RenderedEmail
    ) -> EmailTransportResult:
        self.ensure_available()
        domain, digest = _recipient_log_meta(recipient)
        outbound = OutboundEmailMessage(
            recipient=recipient,
            from_address=self._from_address,
            template=rendered.template,
            subject=rendered.subject,
            html_body=rendered.html_body,
            text_body=rendered.text_body,
        )

        total_attempts = max(1, self._retry.max_retries + 1)
        last_error: EmailTransportError | None = None

        for attempt in range(1, total_attempts + 1):
            logger.info(
                "email_dispatch_attempt",
                provider=self._transport.provider_name,
                template=rendered.template,
                attempt=attempt,
                recipient_domain=domain,
                recipient_hash_prefix=digest,
            )
            try:
                result = await self._transport.send(outbound)
                logger.info(
                    "email_dispatched",
                    provider=result.provider,
                    template=rendered.template,
                    attempt=attempt,
                    recipient_domain=domain,
                    recipient_hash_prefix=digest,
                )
                return result
            except EmailPermanentError as exc:
                last_error = exc
                logger.error(
                    "email_dispatch_permanent_failure",
                    provider=self._transport.provider_name,
                    template=rendered.template,
                    attempt=attempt,
                    recipient_domain=domain,
                    recipient_hash_prefix=digest,
                    exc_type=type(exc).__name__,
                )
                break
            except EmailTransientError as exc:
                last_error = exc
                logger.warning(
                    "email_dispatch_transient_failure",
                    provider=self._transport.provider_name,
                    template=rendered.template,
                    attempt=attempt,
                    recipient_domain=domain,
                    recipient_hash_prefix=digest,
                    exc_type=type(exc).__name__,
                )
                if attempt < total_attempts:
                    delay = min(
                        self._retry.max_delay_seconds,
                        self._retry.base_delay_seconds * (2 ** (attempt - 1)),
                    )
                    if delay > 0:
                        await self._sleep(delay)

        raise AppException(
            code="EMAIL_DELIVERY_FAILED",
            message="Email delivery failed. Please try again shortly.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details={
                "provider": self._transport.provider_name,
                "error_type": type(last_error).__name__ if last_error else "UnknownError",
            },
        )

    async def send_verification_email(
        self, recipient: str, raw_token: str, expires_hours: int
    ) -> None:
        rendered, _action_url = render_verification_email(
            frontend_base_url=self._frontend_base_url,
            raw_token=raw_token,
            expires_hours=expires_hours,
        )
        await self._dispatch_with_retries(recipient=recipient, rendered=rendered)

    async def send_password_reset_email(
        self, recipient: str, raw_token: str, expires_minutes: int
    ) -> None:
        rendered, _action_url = render_password_reset_email(
            frontend_base_url=self._frontend_base_url,
            raw_token=raw_token,
            expires_minutes=expires_minutes,
        )
        await self._dispatch_with_retries(recipient=recipient, rendered=rendered)

    async def send_security_notification(
        self, recipient: str, event_name: str, summary: str
    ) -> None:
        rendered = render_security_notification_email(
            frontend_base_url=self._frontend_base_url,
            event_name=event_name,
            summary=summary,
        )
        await self._dispatch_with_retries(recipient=recipient, rendered=rendered)


class UnconfiguredEmailSender:
    """Fail-closed sender when EMAIL_PROVIDER is disabled, unimplemented, or unsafe."""

    def __init__(self, provider: str) -> None:
        self._provider = provider

    @property
    def is_external_delivery(self) -> bool:
        return False

    @property
    def delivery_status(self) -> DeliveryStatus:
        return "in_memory_captured"

    def ensure_available(self) -> None:
        raise AppException(
            code="EMAIL_DELIVERY_UNAVAILABLE",
            message="Email delivery is not configured on this server.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details={"provider": self._provider},
        )

    async def send_verification_email(
        self, recipient: str, raw_token: str, expires_hours: int
    ) -> None:
        _ = (recipient, raw_token, expires_hours)
        self.ensure_available()

    async def send_password_reset_email(
        self, recipient: str, raw_token: str, expires_minutes: int
    ) -> None:
        _ = (recipient, raw_token, expires_minutes)
        self.ensure_available()

    async def send_security_notification(
        self, recipient: str, event_name: str, summary: str
    ) -> None:
        _ = (recipient, event_name, summary)
        self.ensure_available()


def build_email_sender(settings: Settings) -> EmailSender:
    """Instantiate configured email sender or fail closed when unconfigured/unapproved."""
    if settings.email_provider == "in_memory" and settings.app_env in {"development", "test"}:
        return InMemoryEmailSender(frontend_base_url=settings.frontend_base_url)

    if (
        settings.email_provider == "smtp"
        and settings.email_from_address
        and settings.email_smtp_host
    ):
        transport = SMTPTransport(
            host=settings.email_smtp_host,
            port=settings.email_smtp_port,
            username=settings.email_smtp_username,
            password=settings.email_smtp_password,
            use_tls=settings.email_smtp_use_tls,
            use_ssl=settings.email_smtp_use_ssl,
            timeout_seconds=settings.email_timeout_seconds,
        )
        return TransactionalEmailSender(
            transport=transport,
            from_address=settings.email_from_address,
            frontend_base_url=settings.frontend_base_url,
            retry_policy=EmailRetryPolicy(
                max_retries=settings.email_max_retries,
                base_delay_seconds=settings.email_retry_base_delay_seconds,
            ),
        )

    # Paid third-party providers ('resend', 'postmark') remain unactivated/fail-closed
    # until explicitly approved and wired with verified credentials.
    return UnconfiguredEmailSender(provider=settings.email_provider)
