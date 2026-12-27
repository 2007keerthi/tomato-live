"""Create accounts and check passwords. The database unique email stops duplicates."""

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models.user import Restaurant, Rider, User, UserRole
from app.schemas.auth import NewAdmin, RegisterBody, UserOut
from app.security import AuthUser, hash_password, password_matches, sign_token

UNIQUE_VIOLATION = "23505"


def _session(user: User) -> tuple[UserOut, str]:
    public = UserOut(id=user.id, role=user.role, name=user.name, email=user.email)
    token = sign_token(AuthUser(id=user.id, role=user.role))
    return public, token


def _insert_user(db: Session, *, role: UserRole, name: str, email: str, password: str) -> User:
    user = User(role=role, name=name, email=email, password_hash=hash_password(password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "sqlstate", None) == UNIQUE_VIOLATION:
            raise ApiError(409, "EMAIL_TAKEN", "An account with this email already exists") from None
        raise
    return user


def register_user(db: Session, body: RegisterBody) -> tuple[UserOut, str]:
    if body.role == "admin":
        raise ApiError(403, "FORBIDDEN", "You cannot register as an admin")
    user = _insert_user(
        db,
        role=UserRole(body.role),
        name=body.name,
        email=str(body.email),
        password=body.password,
    )
    if body.role == "rider":
        db.add(Rider(id=user.id, capacity=2, slots_used=0))
    if body.role == "restaurant":
        db.add(
            Restaurant(id=user.id, lat=body.lat, lng=body.lng, prep_minutes=body.prep_minutes)
        )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "sqlstate", None) == UNIQUE_VIOLATION:
            raise ApiError(409, "EMAIL_TAKEN", "An account with this email already exists") from None
        raise
    db.refresh(user)
    return _session(user)


def login_user(db: Session, email: str, password: str) -> tuple[UserOut, str]:
    user = db.scalar(select(User).where(User.email == email))
    matches = password_matches(password, user.password_hash if user else None)
    if user is None or user.password_hash is None or not matches:
        raise ApiError(401, "INVALID_CREDENTIALS", "Wrong email or password")
    return _session(user)


def get_user(db: Session, user_id: uuid.UUID) -> UserOut:
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(401, "UNAUTHENTICATED", "This account no longer exists")
    return UserOut(id=user.id, role=user.role, name=user.name, email=user.email)


def create_admin(db: Session, body: NewAdmin) -> UserOut:
    user = _insert_user(db, role=UserRole.admin, name=body.name, email=str(body.email), password=body.password)
    db.commit()
    db.refresh(user)
    return UserOut(id=user.id, role=user.role, name=user.name, email=user.email)
