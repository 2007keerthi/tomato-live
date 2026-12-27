"""Who is calling, and whether their role allows this route."""

import uuid
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError
from app.models.user import UserRole
from app.security import AuthUser, decode_token

_LOGIN_HINT = 'Send a token: "Authorization: Bearer <token>"'


def get_current_auth(authorization: Annotated[str | None, Header()] = None) -> AuthUser:
    if authorization is None or not authorization.strip():
        raise ApiError(401, "UNAUTHENTICATED", _LOGIN_HINT)
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token or " " in token:
        raise ApiError(401, "UNAUTHENTICATED", _LOGIN_HINT)
    return decode_token(token)


def require_role(*roles: UserRole):
    """Depend on this to allow only the listed roles. Anyone else gets 403."""

    def checker(user: AuthUser = Depends(get_current_auth)) -> AuthUser:
        if user.role not in roles:
            allowed = ", ".join(role.value for role in roles)
            raise ApiError(403, "FORBIDDEN", f"Only for: {allowed}")
        return user

    return checker


def require_self(
    id: uuid.UUID,
    user: AuthUser = Depends(get_current_auth),
) -> AuthUser:
    """403 unless the id in the URL is the logged-in user."""
    if user.id != id:
        raise ApiError(403, "FORBIDDEN", "You can only do this for your own account")
    return user


CurrentAuth = Annotated[AuthUser, Depends(get_current_auth)]
DbSession = Annotated[Session, Depends(get_db)]
