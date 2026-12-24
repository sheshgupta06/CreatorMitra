"""Unit tests for TokenVaultService (MultiFernet OAuth token encryption vault)."""

import inspect
import json
import sys
from pathlib import Path

import pytest
import structlog.testing
from cryptography.fernet import Fernet

from app.modules.auth.token_vault import (
    EncryptedToken,
    TokenDecryptionError,
    TokenEncryptionError,
    TokenVaultConfigurationError,
    TokenVaultService,
    UnsupportedKeyVersionError,
)
from tests.conftest import build_isolated_settings


def _generate_fernet_key() -> str:
    return Fernet.generate_key().decode("ascii")


def test_encrypt_decrypt_round_trip() -> None:
    key_v1 = _generate_fernet_key()
    settings = build_isolated_settings(
        app_env="test",
        token_encryption_key=key_v1,
        token_encryption_key_version="v1",
    )
    vault = TokenVaultService(settings=settings)
    plaintext = "IGAAX_sample_long_lived_token_1234567890"

    encrypted_first = vault.encrypt_token(plaintext)
    encrypted_second = vault.encrypt_token(plaintext)

    assert isinstance(encrypted_first, EncryptedToken)
    assert encrypted_first.key_version == "v1"
    assert encrypted_first.ciphertext != plaintext
    # Fernet uses a fresh random 128-bit IV on each encryption.
    assert encrypted_first.ciphertext != encrypted_second.ciphertext

    assert vault.decrypt_token(encrypted_first.ciphertext, key_version="v1") == plaintext
    assert vault.decrypt_token(encrypted_first.ciphertext) == plaintext
    assert vault.needs_rotation("v1") is False


def test_previous_key_decryption_across_ring() -> None:
    key_v1 = _generate_fernet_key()
    key_v2 = _generate_fernet_key()
    key_v3 = _generate_fernet_key()
    plaintext = "IGAAX_previous_key_token_abcdef"

    vault_v1 = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_v1,
            token_encryption_key_version="v1",
        )
    )
    encrypted_v1 = vault_v1.encrypt_token(plaintext)

    vault_v2 = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_v2,
            token_encryption_previous_keys=key_v1,
            token_encryption_key_version="v2",
        )
    )
    assert vault_v2.active_key_version == "v2"
    assert vault_v2.supported_key_versions == frozenset({"v1", "v2"})
    assert vault_v2.decrypt_token(encrypted_v1.ciphertext, key_version="v1") == plaintext
    assert vault_v2.decrypt_token(encrypted_v1.ciphertext) == plaintext

    vault_v3 = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_v3,
            token_encryption_previous_keys=f"{key_v2},{key_v1}",
            token_encryption_key_version="v3",
        )
    )
    assert vault_v3.supported_key_versions == frozenset({"v1", "v2", "v3"})
    assert vault_v3.decrypt_token(encrypted_v1.ciphertext, key_version="v1") == plaintext


def test_key_rotation_and_re_encryption_with_current_primary_key() -> None:
    key_v1 = _generate_fernet_key()
    key_v2 = _generate_fernet_key()
    plaintext = "IGAAX_rotatable_access_token_xyz"

    vault_v1 = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_v1,
            token_encryption_key_version="v1",
        )
    )
    legacy_record = vault_v1.encrypt_token(plaintext)

    vault_v2 = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_v2,
            token_encryption_previous_keys=key_v1,
            token_encryption_key_version="v2",
        )
    )
    assert vault_v2.needs_rotation(legacy_record.key_version) is True
    rotated = vault_v2.rotate_token(legacy_record.ciphertext, key_version=legacy_record.key_version)

    assert rotated.key_version == "v2"
    assert rotated.ciphertext != legacy_record.ciphertext
    assert vault_v2.needs_rotation(rotated.key_version) is False

    # Retired v1-only vault must NOT decrypt ciphertext rotated under primary key v2.
    with pytest.raises(TokenDecryptionError):
        vault_v1.decrypt_token(rotated.ciphertext)

    # Once v1 key is retired from configuration, primary v2-only vault must decrypt rotated token.
    vault_v2_only = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_v2,
            token_encryption_key_version="v2",
        )
    )
    assert (
        vault_v2_only.decrypt_token(rotated.ciphertext, key_version=rotated.key_version)
        == plaintext
    )


def test_tampered_or_corrupt_ciphertext_rejected_fail_closed() -> None:
    key_v1 = _generate_fernet_key()
    vault = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_v1,
            token_encryption_key_version="v1",
        )
    )
    encrypted = vault.encrypt_token("IGAAX_secret_integrity_check")

    # Tamper payload byte while keeping valid base64 character alphabet.
    tail_char = "A" if encrypted.ciphertext[-2] != "A" else "B"
    tampered = f"{encrypted.ciphertext[:-2]}{tail_char}{encrypted.ciphertext[-1]}"

    with pytest.raises(TokenDecryptionError):
        vault.decrypt_token(tampered, key_version="v1")

    with pytest.raises(TokenDecryptionError):
        vault.rotate_token(tampered, key_version="v1")

    bad_payloads = (
        "",
        "   ",
        "not-a-fernet-token",
        encrypted.ciphertext[:16],
        "non-ascii-\u2603",
    )
    for bad_payload in bad_payloads:
        with pytest.raises(TokenDecryptionError):
            vault.decrypt_token(bad_payload)
        with pytest.raises(TokenDecryptionError):
            vault.rotate_token(bad_payload)


def test_wrong_key_rejected_fail_closed() -> None:
    key_owner = _generate_fernet_key()
    key_attacker = _generate_fernet_key()
    plaintext = "IGAAX_wrong_key_test_token"

    attacker_vault = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_attacker,
            token_encryption_key_version="v1",
        )
    )
    foreign_ciphertext = attacker_vault.encrypt_token(plaintext).ciphertext

    owner_vault = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_owner,
            token_encryption_key_version="v1",
        )
    )
    with pytest.raises(TokenDecryptionError):
        owner_vault.decrypt_token(foreign_ciphertext, key_version="v1")

    with pytest.raises(TokenDecryptionError):
        owner_vault.rotate_token(foreign_ciphertext, key_version="v1")


def test_missing_or_invalid_keys_fail_closed() -> None:
    # Missing primary key completely.
    with pytest.raises(TokenVaultConfigurationError):
        TokenVaultService(
            settings=build_isolated_settings(app_env="test", token_encryption_key=None)
        )

    # Previous key configured without a primary key must still fail closed.
    prev_only_key = _generate_fernet_key()
    with pytest.raises(TokenVaultConfigurationError):
        TokenVaultService(
            settings=build_isolated_settings(
                app_env="test",
                token_encryption_key=None,
                token_encryption_previous_keys=prev_only_key,
            )
        )

    # Empty plaintext encryption request fails closed.
    valid_vault = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=_generate_fernet_key(),
            token_encryption_key_version="v1",
        )
    )
    with pytest.raises(TokenEncryptionError):
        valid_vault.encrypt_token("")
    with pytest.raises(TokenEncryptionError):
        valid_vault.encrypt_token("   ")


def test_unsupported_key_version_handling() -> None:
    key_v1 = _generate_fernet_key()
    key_v2 = _generate_fernet_key()

    vault_v1_only = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_v1,
            token_encryption_key_version="v1",
        )
    )
    encrypted = vault_v1_only.encrypt_token("IGAAX_version_check_token")

    # Single-key vault rejects any key version other than active v1 (even with valid ciphertext).
    for bad_version in ("", "   ", "v0", "v2", "v99", "legacy", "v" * 33):
        with pytest.raises(UnsupportedKeyVersionError):
            vault_v1_only.decrypt_token(encrypted.ciphertext, key_version=bad_version)
        with pytest.raises(UnsupportedKeyVersionError):
            vault_v1_only.rotate_token(encrypted.ciphertext, key_version=bad_version)
        with pytest.raises(UnsupportedKeyVersionError):
            vault_v1_only.needs_rotation(bad_version)

    # Multi-key vault v2 (with v1 previous) accepts v1 and v2, rejects retired/unknown versions.
    vault_v2 = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_v2,
            token_encryption_previous_keys=key_v1,
            token_encryption_key_version="v2",
        )
    )
    for invalid_v2_version in ("v0", "v3", "unknown"):
        with pytest.raises(UnsupportedKeyVersionError):
            vault_v2.decrypt_token(encrypted.ciphertext, key_version=invalid_v2_version)
        with pytest.raises(UnsupportedKeyVersionError):
            vault_v2.rotate_token(encrypted.ciphertext, key_version=invalid_v2_version)

    # Retired key version v1 must fail closed once k1 is removed from the ring.
    vault_v2_retired_v1 = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_v2,
            token_encryption_key_version="v2",
        )
    )
    with pytest.raises(UnsupportedKeyVersionError):
        vault_v2_retired_v1.decrypt_token(encrypted.ciphertext, key_version="v1")

    # Explicit supported_key_versions works for custom non-vN tags and fails closed otherwise.
    custom_vault = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_v2,
            token_encryption_previous_keys=key_v1,
            token_encryption_key_version="prod-2026-12",
        ),
        supported_key_versions=("prod-2026-12", "prod-2026-11"),
    )
    assert custom_vault.decrypt_token(encrypted.ciphertext, key_version="prod-2026-11") == (
        "IGAAX_version_check_token"
    )
    with pytest.raises(UnsupportedKeyVersionError):
        custom_vault.decrypt_token(encrypted.ciphertext, key_version="prod-2026-10")

    with pytest.raises(TokenVaultConfigurationError):
        TokenVaultService(
            settings=build_isolated_settings(
                app_env="test",
                token_encryption_key=key_v2,
                token_encryption_key_version="prod-2026-12",
            ),
            supported_key_versions=("prod-2026-11",),
        )


def test_secrets_never_appear_in_logs_repr_or_exception_messages() -> None:
    key_v1 = _generate_fernet_key()
    key_v2 = _generate_fernet_key()
    plaintext = "IGAAX_ULTRA_SECRET_TOKEN_987654321"
    other_vault = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_v1,
            token_encryption_key_version="v1",
        )
    )
    other_encrypted = other_vault.encrypt_token(plaintext)

    vault = TokenVaultService(
        settings=build_isolated_settings(
            app_env="test",
            token_encryption_key=key_v2,
            token_encryption_key_version="v2",
        )
    )
    encrypted = vault.encrypt_token(plaintext)

    assert plaintext not in repr(encrypted)
    assert encrypted.ciphertext not in repr(encrypted)
    assert key_v2 not in repr(vault)

    exception_messages: list[str] = []
    with structlog.testing.capture_logs() as captured:
        vault.decrypt_token(encrypted.ciphertext, key_version="v2")
        try:
            vault.decrypt_token(other_encrypted.ciphertext, key_version="v2")
        except TokenDecryptionError as exc:
            exception_messages.append(str(exc))
        try:
            vault.decrypt_token(encrypted.ciphertext, key_version="v99")
        except UnsupportedKeyVersionError as exc:
            exception_messages.append(str(exc))
        try:
            vault.rotate_token("tampered_ciphertext_value", key_version="v2")
        except TokenDecryptionError as exc:
            exception_messages.append(str(exc))
        try:
            TokenVaultService(
                settings=build_isolated_settings(app_env="test", token_encryption_key=None)
            )
        except TokenVaultConfigurationError as exc:
            exception_messages.append(str(exc))

    serialized_logs = json.dumps(captured)
    serialized_errors = " | ".join(exception_messages)
    for sensitive in (
        plaintext,
        encrypted.ciphertext,
        other_encrypted.ciphertext,
        "tampered_ciphertext_value",
        key_v1,
        key_v2,
        "v99",
    ):
        assert sensitive not in serialized_logs
        assert sensitive not in serialized_errors


def test_token_vault_module_has_no_fastapi_or_external_io_dependencies() -> None:
    import app.modules.auth.token_vault as token_vault_module

    source_text = Path(inspect.getfile(token_vault_module)).read_text(encoding="utf-8")
    for forbidden_import in ("fastapi", "httpx", "redis", "sqlalchemy", "signed_request"):
        assert forbidden_import not in source_text
    assert "token_vault" in sys.modules["app.modules.auth.token_vault"].__name__
