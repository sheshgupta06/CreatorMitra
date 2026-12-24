"""Google OIDC with PKCE verification and JWKS ID token validation."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode, urlsplit

import httpx
import jwt
from fastapi import status
from jwt import InvalidTokenError, PyJWK

from app.core.config import Settings
from app.core.exceptions import AppException
from app.core.logging import get_logger

logger = get_logger(__name__)

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
ALLOWED_GOOGLE_ISSUERS = frozenset({"https://accounts.google.com", "accounts.google.com"})


@dataclass(frozen=True)
class PKCEChallenge:
    """Ephemeral PKCE verifier, S256 challenge, OAuth state, and OIDC nonce bundle."""

    state: str
    nonce: str
    code_verifier: str
    code_challenge: str


@dataclass(frozen=True)
class VerifiedGoogleClaims:
    """Validated claims extracted from a verified Google OIDC ID token."""

    sub: str
    email: str
    email_verified: bool
    display_name: str | None = None


@dataclass(frozen=True)
class GoogleOAuthReadiness:
    """Non-secret readiness summary for Google OIDC configuration."""

    configured: bool
    client_id_configured: bool
    client_secret_configured: bool
    redirect_uri_valid: bool
    issuer_valid: bool
    jwks_url_valid: bool
    issues: tuple[str, ...]


def inspect_google_oauth_readiness(settings: Settings) -> GoogleOAuthReadiness:
    """Inspect Google OIDC config readiness without exposing credentials."""
    issues: list[str] = []
    cid_ok = bool(settings.google_client_id and settings.google_client_id.strip())
    csec_ok = bool(settings.google_client_secret and settings.google_client_secret.strip())

    redirect_ok = False
    if settings.google_redirect_uri:
        parsed_redir = urlsplit(settings.google_redirect_uri)
        if parsed_redir.scheme.lower() in {"http", "https"} and parsed_redir.netloc:
            if settings.app_env in {"staging", "production"} and (
                parsed_redir.scheme.lower() != "https"
            ):
                issues.append("GOOGLE_REDIRECT_URI must use https:// in staging/production.")
            else:
                redirect_ok = True
        else:
            issues.append("GOOGLE_REDIRECT_URI must be a valid URL.")
    else:
        issues.append("GOOGLE_REDIRECT_URI is not configured.")

    if not cid_ok:
        issues.append("GOOGLE_CLIENT_ID is not configured.")
    if not csec_ok:
        issues.append("GOOGLE_CLIENT_SECRET is not configured.")

    issuer_ok = settings.google_issuer in ALLOWED_GOOGLE_ISSUERS
    if not issuer_ok:
        issues.append("GOOGLE_ISSUER must be https://accounts.google.com or accounts.google.com.")

    jwks_parts = urlsplit(settings.google_jwks_url)
    jwks_ok = jwks_parts.scheme.lower() == "https" and bool(jwks_parts.netloc)
    if not jwks_ok:
        issues.append("GOOGLE_JWKS_URL must be a valid https:// URL.")

    configured = cid_ok and csec_ok and redirect_ok and issuer_ok and jwks_ok
    return GoogleOAuthReadiness(
        configured=configured,
        client_id_configured=cid_ok,
        client_secret_configured=csec_ok,
        redirect_uri_valid=redirect_ok,
        issuer_valid=issuer_ok,
        jwks_url_valid=jwks_ok,
        issues=tuple(issues),
    )


def generate_pkce_challenge() -> PKCEChallenge:
    """Generate CSPRNG PKCE verifier, S256 challenge, CSRF state, and OIDC nonce."""
    code_verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    code_challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return PKCEChallenge(
        state=secrets.token_urlsafe(32),
        nonce=secrets.token_urlsafe(32),
        code_verifier=code_verifier,
        code_challenge=code_challenge,
    )


class GoogleOIDCClient:
    """Handles Google OIDC authorization URLs, PKCE code exchange, and ID token verification."""

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
        jwks_provider: Callable[[str], dict[str, Any]] | None = None,
    ) -> None:
        self._settings = settings
        self._http_client = http_client
        self._jwks_provider = jwks_provider
        self._jwks_cache: dict[str, Any] | None = None
        self._jwks_cache_expires_at: float = 0.0

    def _require_oidc_config(self) -> tuple[str, str, str]:
        if (
            not self._settings.google_client_id
            or not self._settings.google_client_secret
            or not self._settings.google_redirect_uri
        ):
            raise AppException(
                code="GOOGLE_OAUTH_NOT_CONFIGURED",
                message="Google authentication is not configured on this server.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return (
            self._settings.google_client_id,
            self._settings.google_client_secret,
            self._settings.google_redirect_uri,
        )

    def build_authorization_url(self, challenge: PKCEChallenge) -> str:
        """Build Google OIDC authorization URL with PKCE S256, state, and nonce."""
        client_id, _, redirect_uri = self._require_oidc_config()
        params = urlencode(
            {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": "openid email profile",
                "state": challenge.state,
                "nonce": challenge.nonce,
                "code_challenge": challenge.code_challenge,
                "code_challenge_method": "S256",
                "prompt": "select_account",
            }
        )
        return f"{GOOGLE_AUTH_URL}?{params}"

    async def exchange_code(self, *, code: str, code_verifier: str) -> str:
        """Exchange authorization code + PKCE verifier for Google OIDC ID token."""
        client_id, client_secret, redirect_uri = self._require_oidc_config()
        payload = {
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": code_verifier,
        }
        close_after = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=10.0)
        try:
            response = await client.post(GOOGLE_TOKEN_URL, data=payload)
        except httpx.HTTPError as exc:
            logger.warning("google_token_exchange_http_error", exc_type=type(exc).__name__)
            raise AppException(
                code="GOOGLE_AUTH_FAILED",
                message="Google authentication could not be completed.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            ) from exc
        finally:
            if close_after:
                await client.aclose()

        if response.status_code != 200:
            logger.warning("google_token_exchange_rejected", status_code=response.status_code)
            raise AppException(
                code="GOOGLE_AUTH_FAILED",
                message="Google authentication could not be completed.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        body = response.json()
        id_token = body.get("id_token") if isinstance(body, dict) else None
        if not isinstance(id_token, str) or not id_token.strip():
            raise AppException(
                code="GOOGLE_AUTH_FAILED",
                message="Google authentication could not be completed.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        return id_token

    async def _fetch_jwks(self, *, force_refresh: bool = False) -> dict[str, Any]:
        if self._jwks_provider is not None:
            return self._jwks_provider(self._settings.google_jwks_url)

        now = time.monotonic()
        if (
            not force_refresh
            and self._jwks_cache is not None
            and now < self._jwks_cache_expires_at
        ):
            return self._jwks_cache

        close_after = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=10.0)
        try:
            response = await client.get(self._settings.google_jwks_url)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or not isinstance(payload.get("keys"), list):
                raise ValueError("Invalid JWKS payload.")
            self._jwks_cache = payload
            self._jwks_cache_expires_at = (
                time.monotonic() + self._settings.google_jwks_cache_ttl_seconds
            )
            return payload
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("google_jwks_fetch_failed", exc_type=type(exc).__name__)
            raise AppException(
                code="GOOGLE_AUTH_FAILED",
                message="Google authentication could not be verified.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            ) from exc
        finally:
            if close_after:
                await client.aclose()

    @staticmethod
    def _select_jwk(jwks: dict[str, Any], kid: str | None) -> dict[str, Any] | None:
        keys = jwks.get("keys", [])
        for key_dict in keys:
            if isinstance(key_dict, dict) and (kid is None or key_dict.get("kid") == kid):
                return key_dict
        return None

    async def verify_id_token(
        self,
        *,
        id_token: str,
        expected_nonce: str | None,
        require_nonce: bool = True,
    ) -> VerifiedGoogleClaims:
        """Verify Google ID token RS256 signature, issuer, audience, expiry, nonce, and email."""
        client_id = self._settings.google_client_id
        if not client_id:
            raise AppException(
                code="GOOGLE_OAUTH_NOT_CONFIGURED",
                message="Google authentication is not configured on this server.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        try:
            unverified_header = jwt.get_unverified_header(id_token)
        except InvalidTokenError as exc:
            raise AppException(
                code="GOOGLE_AUTH_FAILED",
                message="Google authentication could not be verified.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            ) from exc

        kid_val = unverified_header.get("kid")
        kid = str(kid_val) if kid_val is not None else None
        jwks = await self._fetch_jwks()
        matched_jwk = self._select_jwk(jwks, kid)
        if matched_jwk is None and kid is not None:
            # Refresh JWKS once on cache miss in case Google rotated signing keys.
            jwks = await self._fetch_jwks(force_refresh=True)
            matched_jwk = self._select_jwk(jwks, kid)

        if matched_jwk is None:
            raise AppException(
                code="GOOGLE_AUTH_FAILED",
                message="Google authentication could not be verified.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            signing_key = PyJWK.from_dict(matched_jwk)
            claims: dict[str, Any] = jwt.decode(
                id_token,
                signing_key.key,
                algorithms=["RS256"],
                audience=client_id,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            )
        except InvalidTokenError as exc:
            logger.warning("google_id_token_decode_failed", exc_type=type(exc).__name__)
            raise AppException(
                code="GOOGLE_AUTH_FAILED",
                message="Google authentication could not be verified.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            ) from exc

        issuer = claims.get("iss")
        if issuer not in ALLOWED_GOOGLE_ISSUERS and issuer != self._settings.google_issuer:
            raise AppException(
                code="GOOGLE_AUTH_FAILED",
                message="Google authentication could not be verified.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        if require_nonce:
            token_nonce = claims.get("nonce")
            if (
                not isinstance(token_nonce, str)
                or not isinstance(expected_nonce, str)
                or not expected_nonce
                or not hmac.compare_digest(token_nonce, expected_nonce)
            ):
                raise AppException(
                    code="GOOGLE_AUTH_FAILED",
                    message="Google authentication could not be verified.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )

        sub = claims.get("sub")
        email = claims.get("email")
        email_verified = claims.get("email_verified")
        display_name = claims.get("name")

        if (
            not isinstance(sub, str)
            or not sub.strip()
            or not isinstance(email, str)
            or not email.strip()
            or email_verified is not True
        ):
            raise AppException(
                code="GOOGLE_EMAIL_NOT_VERIFIED",
                message="A verified Google email address is required.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        cleaned_display = (
            display_name.strip()
            if isinstance(display_name, str) and display_name.strip()
            else None
        )
        return VerifiedGoogleClaims(
            sub=sub.strip(),
            email=email.strip().lower(),
            email_verified=True,
            display_name=cleaned_display,
        )
