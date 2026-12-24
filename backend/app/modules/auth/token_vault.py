"""Symmetric MultiFernet OAuth token encryption vault for at-rest token protection."""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_VERSION_TAG_PATTERN = re.compile(r"^v([1-9]\d*)$")
_MAX_KEY_VERSION_LENGTH = 32


class TokenVaultError(Exception):
    """Base error raised by TokenVaultService without exposing secret material."""


class TokenVaultConfigurationError(TokenVaultError):
    """Raised when token encryption key configuration is missing or invalid."""


class UnsupportedKeyVersionError(TokenVaultError):
    """Raised when a token key version is unknown or no longer supported."""


class TokenEncryptionError(TokenVaultError):
    """Raised when plaintext token encryption fails validation."""


class TokenDecryptionError(TokenVaultError):
    """Raised when encrypted token payload fails verification or decryption."""


@dataclass(frozen=True)
class EncryptedToken:
    """Ciphertext and active key version produced by TokenVaultService."""

    ciphertext: str
    key_version: str

    def __repr__(self) -> str:
        return f"EncryptedToken(ciphertext='[REDACTED]', key_version={self.key_version!r})"


def _resolve_supported_key_versions(
    active_version: str,
    key_ring_size: int,
    explicit_versions: Iterable[str] | None,
) -> frozenset[str]:
    """Build fail-closed allowlist of supported key versions for decryption/rotation."""
    if explicit_versions is not None:
        normalized_versions: set[str] = set()
        for raw_version in explicit_versions:
            if not isinstance(raw_version, str):
                raise TokenVaultConfigurationError("Supported key versions must be strings.")
            cleaned = raw_version.strip()
            if not cleaned or len(cleaned) > _MAX_KEY_VERSION_LENGTH:
                raise TokenVaultConfigurationError(
                    "Each supported key version must be between 1 and 32 characters."
                )
            normalized_versions.add(cleaned)
        if active_version not in normalized_versions:
            raise TokenVaultConfigurationError(
                "Active token encryption key version must be included in supported_key_versions."
            )
        return frozenset(normalized_versions)

    if key_ring_size == 1:
        return frozenset({active_version})

    match = _VERSION_TAG_PATTERN.fullmatch(active_version)
    if match is None:
        # Fail closed for custom non-numeric version tags unless caller declares historical tags.
        return frozenset({active_version})

    active_num = int(match.group(1))
    min_supported = max(1, active_num - key_ring_size + 1)
    return frozenset(f"v{version_num}" for version_num in range(min_supported, active_num + 1))


class TokenVaultService:
    """Encrypts, decrypts, and rotates OAuth tokens using MultiFernet key rings."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        supported_key_versions: Iterable[str] | None = None,
    ) -> None:
        cfg = settings if settings is not None else get_settings()

        primary_key = (cfg.token_encryption_key or "").strip()
        if not primary_key:
            logger.error("token_vault_configuration_failed", reason="missing_primary_key")
            raise TokenVaultConfigurationError("Primary token encryption key is not configured.")

        raw_ring = cfg.token_encryption_key_ring
        ordered_ring = list(dict.fromkeys(key.strip() for key in raw_ring if key and key.strip()))
        if not ordered_ring or ordered_ring[0] != primary_key:
            logger.error("token_vault_configuration_failed", reason="invalid_key_ring")
            raise TokenVaultConfigurationError("Token encryption key ring is invalid or empty.")

        active_version = (cfg.token_encryption_key_version or "").strip()
        if not active_version or len(active_version) > _MAX_KEY_VERSION_LENGTH:
            logger.error("token_vault_configuration_failed", reason="invalid_active_key_version")
            raise TokenVaultConfigurationError(
                "Active token encryption key version must be between 1 and 32 characters."
            )

        try:
            fernets = [Fernet(raw_key.encode("ascii")) for raw_key in ordered_ring]
        except (UnicodeEncodeError, ValueError, TypeError) as exc:
            logger.error("token_vault_configuration_failed", reason="invalid_fernet_key")
            raise TokenVaultConfigurationError(
                "Token encryption key ring contains an invalid Fernet key."
            ) from exc

        self._active_key_version = active_version
        self._supported_key_versions = _resolve_supported_key_versions(
            active_version=active_version,
            key_ring_size=len(ordered_ring),
            explicit_versions=supported_key_versions,
        )
        self._key_ring_size = len(fernets)
        self._multi_fernet = MultiFernet(fernets)

    def __repr__(self) -> str:
        return (
            f"TokenVaultService(active_key_version={self._active_key_version!r}, "
            f"key_ring_size={self._key_ring_size})"
        )

    @property
    def active_key_version(self) -> str:
        """Return the active key version stamped on newly encrypted or rotated tokens."""
        return self._active_key_version

    @property
    def supported_key_versions(self) -> frozenset[str]:
        """Return the fail-closed set of key versions accepted by this vault instance."""
        return self._supported_key_versions

    def validate_key_version(self, key_version: str) -> str:
        """Validate that a stored key version is supported by the active key ring."""
        if not isinstance(key_version, str):
            logger.warning("token_vault_unsupported_key_version", reason="non_string_version")
            raise UnsupportedKeyVersionError("Unsupported token encryption key version.")

        cleaned = key_version.strip()
        if (
            not cleaned
            or len(cleaned) > _MAX_KEY_VERSION_LENGTH
            or cleaned not in self._supported_key_versions
        ):
            logger.warning(
                "token_vault_unsupported_key_version",
                active_key_version=self._active_key_version,
            )
            raise UnsupportedKeyVersionError("Unsupported token encryption key version.")
        return cleaned

    def needs_rotation(self, key_version: str) -> bool:
        """Return True when a supported stored token is not encrypted with the active version."""
        validated = self.validate_key_version(key_version)
        return validated != self._active_key_version

    def encrypt_token(self, plaintext_token: str) -> EncryptedToken:
        """Encrypt a plaintext OAuth token using the active primary Fernet key."""
        if not isinstance(plaintext_token, str) or not plaintext_token.strip():
            raise TokenEncryptionError("Plaintext token must be a non-empty string.")

        ciphertext_bytes = self._multi_fernet.encrypt(plaintext_token.encode("utf-8"))
        return EncryptedToken(
            ciphertext=ciphertext_bytes.decode("ascii"),
            key_version=self._active_key_version,
        )

    def _prepare_ciphertext(
        self,
        encrypted_token: str,
        key_version: str | None,
        *,
        operation: str,
    ) -> bytes:
        """Validate key version and return ASCII-encoded ciphertext bytes."""
        if key_version is not None:
            self.validate_key_version(key_version)

        if not isinstance(encrypted_token, str) or not encrypted_token.strip():
            logger.warning(f"token_vault_{operation}_failed", reason="empty_ciphertext")
            raise TokenDecryptionError("Encrypted token payload is invalid or empty.")

        try:
            return encrypted_token.strip().encode("ascii")
        except UnicodeEncodeError as exc:
            logger.warning(
                f"token_vault_{operation}_failed",
                active_key_version=self._active_key_version,
            )
            raise TokenDecryptionError(
                "Encrypted token payload contains invalid encoding."
            ) from exc

    def decrypt_token(self, encrypted_token: str, key_version: str | None = None) -> str:
        """Decrypt an encrypted OAuth token after fail-closed version and HMAC checks."""
        token_bytes = self._prepare_ciphertext(
            encrypted_token,
            key_version,
            operation="decryption",
        )
        try:
            plaintext_bytes = self._multi_fernet.decrypt(token_bytes)
            return plaintext_bytes.decode("utf-8")
        except (InvalidToken, UnicodeDecodeError, ValueError, TypeError) as exc:
            logger.warning(
                "token_vault_decryption_failed",
                active_key_version=self._active_key_version,
            )
            raise TokenDecryptionError("Failed to decrypt stored OAuth token.") from exc

    def rotate_token(
        self,
        encrypted_token: str,
        key_version: str | None = None,
    ) -> EncryptedToken:
        """Decrypt with any active/previous key in ring and re-encrypt with current primary key."""
        token_bytes = self._prepare_ciphertext(
            encrypted_token,
            key_version,
            operation="rotation",
        )
        try:
            rotated_bytes = self._multi_fernet.rotate(token_bytes)
        except (InvalidToken, ValueError, TypeError) as exc:
            logger.warning(
                "token_vault_rotation_failed",
                active_key_version=self._active_key_version,
            )
            raise TokenDecryptionError("Failed to rotate encrypted OAuth token.") from exc

        return EncryptedToken(
            ciphertext=rotated_bytes.decode("ascii"),
            key_version=self._active_key_version,
        )
