"""Passwords and login tokens."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.config import settings
from app.errors import ApiError
from app.models.user import UserRole

HASH_ROUNDS = 10
TOKEN_HOURS = 24
# Checked when the email is unknown, so a missing account takes about as long as a wrong password.
UNKNOWN_PASSWORD_HASH = bcrypt.hashpw(b"no such user", bcrypt.gensalt(rounds=HASH_ROUNDS))


@dataclass(frozen=True)
class AuthUser:
    id: uuid.UUID
    role: UserRole


def hash_password(password: str) -> str:
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=HASH_ROUNDS))
    return hashed.decode("ascii")


def password_matches(password: str, password_hash: str | None) -> bool:
    hashed = password_hash.encode("ascii") if password_hash else UNKNOWN_PASSWORD_HASH
    return bcrypt.checkpw(password.encode("utf-8"), hashed)


def sign_token(user: AuthUser) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user.id),
        "role": user.role.value,
        "iat": now,
        "exp": now + timedelta(hours=TOKEN_HOURS),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str) -> AuthUser:
    try:
        # Name the algorithm here. A token that asks for a different one is rejected.
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        return AuthUser(id=uuid.UUID(str(payload["sub"])), role=UserRole(payload["role"]))
    except (jwt.PyJWTError, ValueError, KeyError, TypeError):
        raise ApiError(401, "UNAUTHENTICATED", "The token is not valid or has expired") from None
