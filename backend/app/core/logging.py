"""Structured JSON logging with automatic sensitive-field redaction."""

import logging
import sys
from collections.abc import MutableMapping
from typing import Any, cast

import structlog

SENSITIVE_KEYS = frozenset(
    {
        "password",
        "password_hash",
        "token",
        "access_token",
        "instagram_access_token",
        "short_lived_token",
        "long_lived_token",
        "refresh_token",
        "refresh_token_hash",
        "csrf_token",
        "x-csrf-token",
        "secret",
        "secret_key",
        "app_secret",
        "client_secret",
        "instagram_app_secret",
        "meta_app_secret",
        "jwt_signing_key",
        "api_key",
        "authorization",
        "cookie",
        "set-cookie",
        "encrypted_access_token",
        "encryption_key",
        "token_encryption_key",
        "token_encryption_previous_keys",
        "data_deletion_hash_pepper",
        "signed_request",
        "code",
        "oauth_code",
        "auth_code",
        "authorization_code",
        "code_verifier",
        "nonce",
        "verification_token",
        "reset_token",
        "id_token",
        "email_api_key",
        "email_smtp_password",
        "smtp_password",
        "ai_gemini_api_key",
        "ai_openai_api_key",
        "gemini_api_key",
        "openai_api_key",
        "x-goog-api-key",
        "redis_url",
        "database_url",
        "direct_database_url",
        "test_database_url",
    }
)


def redact_sensitive_fields(
    _logger: Any, _method_name: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    """Scrub sensitive keys from structured log events before serialization."""
    for key in list(event_dict.keys()):
        lowered = str(key).lower()
        if lowered in SENSITIVE_KEYS or any(
            s in lowered
            for s in (
                "password",
                "secret",
                "token",
                "signing_key",
                "encryption_key",
                "fernet_key",
                "pepper",
                "signed_request",
                "cookie",
                "code_verifier",
            )
        ):
            event_dict[key] = "[REDACTED]"
    return event_dict


def configure_logging(log_level: str = "INFO") -> None:
    """Configure stdlib logging and structlog JSON rendering."""
    level = getattr(logging, log_level.upper(), logging.INFO)

    for logger_name in ("httpx", "httpcore"):
        logging.getLogger(logger_name).setLevel(logging.WARNING)

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
        force=True,
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            redact_sensitive_fields,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a bound structlog logger."""
    return cast(structlog.stdlib.BoundLogger, structlog.get_logger(name))
