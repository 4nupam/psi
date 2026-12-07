"""Cryptographic primitives: Argon2id passwords, JWT tokens, and Fernet assistant tokens."""

import base64
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from cryptography.fernet import Fernet, InvalidToken
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import get_settings
from app.core.exceptions import AppError

_password_hasher = PasswordHash((Argon2Hasher(),))


def hash_password(plain_password: str) -> str:
    """Hash a password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(plain_password, password_hash)
    except (UnknownHashError, ValueError, TypeError):
        return False


def create_access_token(
    *,
    user_id: UUID,
    organization_id: UUID,
    role: str,
    expires_minutes: int | None = None,
) -> str:
    """Issue a signed JWT strictly scoped to admin dashboard access."""
    settings = get_settings()
    now = datetime.now(UTC)
    ttl = expires_minutes if expires_minutes is not None else settings.jwt_access_token_expire_minutes
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "org_id": str(organization_id),
        "role": role,
        "token_type": "admin_access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate an admin JWT, rejecting invalid or non-admin tokens."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AppError(
            code="TOKEN_EXPIRED",
            message="Authentication token has expired. Please log in again.",
            status_code=401,
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise AppError(
            code="INVALID_TOKEN",
            message="Invalid authentication token.",
            status_code=401,
        ) from exc

    if payload.get("token_type") != "admin_access":
        raise AppError(
            code="INVALID_TOKEN_SCOPE",
            message="Token is not authorized for administrative access.",
            status_code=403,
        )
    return payload


def _get_fernet() -> Fernet:
    settings = get_settings()
    key_str = settings.token_encryption_key.strip()
    if key_str:
        return Fernet(key_str.encode("utf-8"))
    # Fallback deterministic derivation from jwt_secret_key for ephemeral test runs
    digest = hashlib.sha256(settings.jwt_secret_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def generate_assistant_token() -> tuple[str, str, str, str]:
    """Generate an opaque assistant token and its storage representations.

    Returns:
        (raw_token, token_hash_sha256, token_encrypted, token_prefix)
    """
    raw_token = f"ast_{secrets.token_urlsafe(32)}"
    token_hash = hash_assistant_token(raw_token)
    token_encrypted = encrypt_assistant_token(raw_token)
    token_prefix = f"{raw_token[:12]}..."
    return raw_token, token_hash, token_encrypted, token_prefix


def hash_assistant_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest of an assistant token for server-side lookup."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def encrypt_assistant_token(raw_token: str) -> str:
    """Encrypt an assistant token with Fernet for authorized org-owner display."""
    return _get_fernet().encrypt(raw_token.encode("utf-8")).decode("utf-8")


def decrypt_assistant_token(token_encrypted: str) -> str:
    """Decrypt an assistant token for authorized org-owner dashboard retrieval."""
    try:
        return _get_fernet().decrypt(token_encrypted.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise AppError(
            code="TOKEN_DECRYPTION_FAILED",
            message="Unable to decrypt assistant token with current server key.",
            status_code=500,
        ) from exc
