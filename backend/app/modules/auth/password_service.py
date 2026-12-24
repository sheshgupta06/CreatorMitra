"""Argon2id password policy enforcement, hashing, and constant-time verification."""

from __future__ import annotations

import base64
import hmac
import os
from dataclasses import dataclass

from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from fastapi import status

from app.core.exceptions import AppException


@dataclass(frozen=True)
class Argon2Parameters:
    """OWASP-aligned Argon2id work factor parameters encoded in PHC strings."""

    memory_cost_kib: int = 65536
    time_cost: int = 3
    parallelism: int = 1
    salt_length_bytes: int = 16
    hash_length_bytes: int = 32


def _b64_encode_nopad(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii").rstrip("=")


def _b64_decode_nopad(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.b64decode(encoded + padding, validate=True)


def _derive_argon2id(
    password: str,
    salt: bytes,
    params: Argon2Parameters,
) -> bytes:
    kdf = Argon2id(
        salt=salt,
        length=params.hash_length_bytes,
        iterations=params.time_cost,
        lanes=params.parallelism,
        memory_cost=params.memory_cost_kib,
    )
    return kdf.derive(password.encode("utf-8"))


def _parse_phc_argon2id(encoded_hash: str) -> tuple[Argon2Parameters, bytes, bytes] | None:
    """Parse `$argon2id$v=19$m=...,t=...,p=...$<salt>$<hash>` without raising."""
    parts = encoded_hash.split("$")
    if len(parts) != 6 or parts[0] != "" or parts[1] != "argon2id":
        return None
    if parts[2] != "v=19":
        return None

    param_map: dict[str, int] = {}
    for item in parts[3].split(","):
        if "=" not in item:
            return None
        key, val = item.split("=", 1)
        if key not in {"m", "t", "p"} or not val.isdigit():
            return None
        param_map[key] = int(val)

    if {"m", "t", "p"} - param_map.keys():
        return None

    try:
        salt = _b64_decode_nopad(parts[4])
        digest = _b64_decode_nopad(parts[5])
    except Exception:
        return None

    if not salt or not digest:
        return None

    params = Argon2Parameters(
        memory_cost_kib=param_map["m"],
        time_cost=param_map["t"],
        parallelism=param_map["p"],
        salt_length_bytes=len(salt),
        hash_length_bytes=len(digest),
    )
    return params, salt, digest


class PasswordService:
    """Argon2id password hashing, policy checking, and constant-time dummy verification."""

    MIN_LENGTH = 10
    MAX_LENGTH = 128

    def __init__(self, params: Argon2Parameters | None = None) -> None:
        self._params = params or Argon2Parameters()
        # Precompute a valid dummy hash matching configured cost to prevent timing side channels.
        self._dummy_hash = self.hash_password("CreatorMitra-Dummy-Timing-Guard-99!")

    @property
    def dummy_hash(self) -> str:
        """Return an Argon2id PHC hash usable for constant-time unknown-account checks."""
        return self._dummy_hash

    def validate_password_policy(self, password: str, email: str | None = None) -> None:
        """Enforce baseline password length and reject empty/email-identical passwords."""
        if not isinstance(password, str):
            raise AppException(
                code="PASSWORD_POLICY_VIOLATION",
                message="Password must be between 10 and 128 characters.",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        if len(password) < self.MIN_LENGTH or len(password) > self.MAX_LENGTH:
            raise AppException(
                code="PASSWORD_POLICY_VIOLATION",
                message="Password must be between 10 and 128 characters.",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        if not password.strip():
            raise AppException(
                code="PASSWORD_POLICY_VIOLATION",
                message="Password must not consist solely of whitespace.",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        if email and password.strip().lower() == email.strip().lower():
            raise AppException(
                code="PASSWORD_POLICY_VIOLATION",
                message="Password must not match your email address.",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

    def hash_password(self, password: str) -> str:
        """Hash a password with Argon2id using a fresh 16-byte CSPRNG salt."""
        salt = os.urandom(self._params.salt_length_bytes)
        digest = _derive_argon2id(password, salt, self._params)
        return (
            f"$argon2id$v=19$m={self._params.memory_cost_kib},"
            f"t={self._params.time_cost},p={self._params.parallelism}"
            f"${_b64_encode_nopad(salt)}${_b64_encode_nopad(digest)}"
        )

    def verify_password(self, plain_password: str, encoded_hash: str | None) -> bool:
        """Verify candidate password in constant time; fall back to dummy work if missing."""
        parsed = _parse_phc_argon2id(encoded_hash) if encoded_hash else None
        if parsed is None:
            self.verify_dummy(plain_password)
            return False

        params, salt, expected_digest = parsed
        try:
            candidate_digest = _derive_argon2id(plain_password, salt, params)
        except (InvalidKey, ValueError):
            return False
        return hmac.compare_digest(candidate_digest, expected_digest)

    def verify_dummy(self, plain_password: str) -> bool:
        """Execute full Argon2id work against the dummy hash and always return False."""
        parsed = _parse_phc_argon2id(self._dummy_hash)
        if parsed is not None:
            params, salt, _expected = parsed
            _ = _derive_argon2id(plain_password, salt, params)
        return False

    def needs_rehash(self, encoded_hash: str) -> bool:
        """Return True if stored PHC parameters differ from active policy."""
        parsed = _parse_phc_argon2id(encoded_hash)
        if parsed is None:
            return True
        params, _, _ = parsed
        return params != self._params
