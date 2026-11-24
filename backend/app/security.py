import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

import jwt
from pwdlib import PasswordHash

from app.config import get_settings, require

_hasher = PasswordHash.recommended()
# Dummy hash that equalises response time when the email is not found.
_DUMMY_HASH = _hasher.hash("dummy-password-for-timing")

ALGORITHM = "HS256"


class Role(StrEnum):
    """Role carried in the token. SUPER_ADMIN is added in Phase 6."""

    ADMIN = "admin"


@dataclass(frozen=True)
class AuthContext:
    """Caller identity taken from a verified token."""

    admin_id: uuid.UUID
    business_id: uuid.UUID


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    return _hasher.verify(password, password_hash or _DUMMY_HASH) and bool(password_hash)


def create_access_token(auth: AuthContext) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(auth.admin_id),
        "business_id": str(auth.business_id),
        "role": Role.ADMIN.value,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, require(settings.jwt_secret, "JWT_SECRET"), ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Raises jwt.PyJWTError if the token is invalid or expired."""
    return jwt.decode(
        token,
        require(get_settings().jwt_secret, "JWT_SECRET"),
        algorithms=[ALGORITHM],
        options={"require": ["sub", "business_id", "role", "exp"]},
    )
