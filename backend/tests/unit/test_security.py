"""Unit tests for Argon2id password hashing, JWT scoping, and Fernet assistant tokens."""

from uuid import uuid4

import pytest

from app.core.exceptions import AppError
from app.core.security import (
    create_access_token,
    decode_access_token,
    decrypt_assistant_token,
    generate_assistant_token,
    hash_assistant_token,
    hash_password,
    verify_password,
)


def test_argon2_password_hash_and_verify() -> None:
    hashed = hash_password("SuperSecret123!")
    assert hashed != "SuperSecret123!"
    assert hashed.startswith("$argon2")
    assert verify_password("SuperSecret123!", hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_access_token_roundtrip_and_invalid_rejected() -> None:
    user_id = uuid4()
    org_id = uuid4()
    token = create_access_token(user_id=user_id, organization_id=org_id, role="admin")
    claims = decode_access_token(token)
    assert claims["sub"] == str(user_id)
    assert claims["org_id"] == str(org_id)
    assert claims["token_type"] == "admin_access"

    with pytest.raises(AppError) as exc_info:
        decode_access_token("not.a.valid.jwt")
    assert exc_info.value.status_code == 401


def test_assistant_token_generation_encryption_and_hashing() -> None:
    raw, token_hash, token_encrypted, prefix = generate_assistant_token()
    assert raw.startswith("ast_")
    assert len(raw) >= 40
    assert prefix.startswith("ast_")
    assert token_hash == hash_assistant_token(raw)
    assert raw not in token_encrypted
    assert decrypt_assistant_token(token_encrypted) == raw
