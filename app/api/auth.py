"""Register, login, and the current user."""

from fastapi import APIRouter

from app.api.deps import CurrentAuth, DbSession
from app.schemas.auth import LoginBody, RegisterBody, SessionOut
from app.services import auth as auth_service

router = APIRouter(tags=["auth"])


@router.post("/api/auth/register", status_code=201, response_model=SessionOut)
def register(body: RegisterBody, db: DbSession) -> SessionOut:
    user, token = auth_service.register_user(db, body)
    return SessionOut(user=user, token=token)


@router.post("/api/auth/login", response_model=SessionOut)
def login(body: LoginBody, db: DbSession) -> SessionOut:
    user, token = auth_service.login_user(db, str(body.email), body.password)
    return SessionOut(user=user, token=token)


@router.get("/api/auth/me")
def me(auth: CurrentAuth, db: DbSession) -> dict:
    return {"user": auth_service.get_user(db, auth.id)}
