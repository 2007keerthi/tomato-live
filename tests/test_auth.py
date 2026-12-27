"""Register, login, and the current-user route."""

import uuid
from concurrent.futures import ThreadPoolExecutor

import jwt
from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.models.user import Restaurant, Rider, User

CUSTOMER = {
    "role": "customer",
    "name": "Asha Customer",
    "email": "asha@example.com",
    "password": "correct-horse",
}


def register(client, body=None, **overrides):
    payload = dict(body or CUSTOMER)
    payload.update(overrides)
    return client.post("/api/auth/register", json=payload)


def test_customer_can_register_and_read_me(client):
    created = register(client)
    assert created.status_code == 201
    body = created.json()
    assert body["user"]["role"] == "customer"
    assert body["user"]["email"] == "asha@example.com"
    assert "password" not in body["user"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['token']}"})
    assert me.status_code == 200
    assert me.json()["user"]["id"] == body["user"]["id"]

    db = SessionLocal()
    try:
        stored = db.get(User, uuid.UUID(body["user"]["id"]))
        assert stored.password_hash != CUSTOMER["password"]
        assert stored.password_hash.startswith("$2")
    finally:
        db.close()


def test_register_normalizes_email_and_name(client):
    response = register(client, email="  Asha@Example.com ", name="  Asha  ")
    assert response.status_code == 201
    assert response.json()["user"]["email"] == "asha@example.com"
    assert response.json()["user"]["name"] == "Asha"


def test_restaurant_and_rider_rows_are_created(client):
    restaurant = register(
        client,
        role="restaurant",
        email="kitchen@example.com",
        lat=12.97,
        lng=77.59,
    )
    assert restaurant.status_code == 201
    rider = register(client, role="rider", email="rider@example.com")
    assert rider.status_code == 201

    db = SessionLocal()
    try:
        kitchen = db.get(Restaurant, uuid.UUID(restaurant.json()["user"]["id"]))
        assert kitchen.lat == 12.97
        assert kitchen.lng == 77.59
        assert kitchen.prep_minutes == 15
        assert db.get(Rider, uuid.UUID(rider.json()["user"]["id"])).capacity == 2
        assert db.scalar(select(Rider).where(Rider.id == uuid.UUID(restaurant.json()["user"]["id"]))) is None
    finally:
        db.close()


def test_admin_cannot_self_register(client):
    response = register(client, role="admin", email="admin@example.com")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_duplicate_email_is_rejected(client):
    assert register(client).status_code == 201
    again = register(client)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "EMAIL_TAKEN"


def test_parallel_registers_with_one_email_create_one_user(client):
    def once(_):
        return register(client, email="race@example.com")

    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(pool.map(once, range(8)))

    assert sorted(response.status_code for response in responses).count(201) == 1
    assert [response.status_code for response in responses].count(409) == 7
    db = SessionLocal()
    try:
        count = db.scalar(select(User).where(User.email == "race@example.com"))
        rows = db.scalars(select(User).where(User.email == "race@example.com")).all()
        assert len(rows) == 1
        assert count is not None
    finally:
        db.close()


def test_short_password_and_bad_restaurant_location_are_400(client):
    short = register(client, password="short")
    assert short.status_code == 400
    assert short.json()["error"]["code"] == "VALIDATION_ERROR"
    assert short.json()["error"]["details"]

    missing = register(client, role="restaurant", email="kitchen@example.com")
    assert missing.status_code == 400
    paths = {item["path"] for item in missing.json()["error"]["details"]}
    assert "lat" in paths
    assert "lng" in paths

    too_far = register(client, role="restaurant", email="north@example.com", lat=86, lng=0)
    assert too_far.status_code == 400


def test_login_and_the_same_error_for_unknown_email(client):
    register(client)
    ok = client.post("/api/auth/login", json={"email": "Asha@Example.com", "password": "correct-horse"})
    assert ok.status_code == 200
    assert ok.json()["user"]["role"] == "customer"

    wrong = client.post("/api/auth/login", json={"email": "asha@example.com", "password": "not-the-password"})
    missing = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "not-the-password"})
    assert wrong.status_code == missing.status_code == 401
    assert wrong.json() == missing.json()
    assert wrong.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert wrong.headers["www-authenticate"] == "Bearer"


def test_me_requires_a_real_token(client):
    missing = client.get("/api/auth/me")
    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "UNAUTHENTICATED"

    garbage = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-token"})
    assert garbage.status_code == 401

    created = register(client)
    user_id = created.json()["user"]["id"]
    header = {"alg": "none", "typ": "JWT"}
    payload = {"sub": user_id, "role": "admin"}
    unsigned = _b64(header) + "." + _b64(payload) + "."
    forged = client.get("/api/auth/me", headers={"Authorization": f"Bearer {unsigned}"})
    assert forged.status_code == 401

    other_alg = jwt.encode(
        {"sub": user_id, "role": "customer"},
        settings.jwt_secret,
        algorithm="HS512",
    )
    rejected = client.get("/api/auth/me", headers={"Authorization": f"Bearer {other_alg}"})
    assert rejected.status_code == 401

    expired = jwt.encode(
        {"sub": user_id, "role": "customer", "exp": 1},
        settings.jwt_secret,
        algorithm="HS256",
    )
    old = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert old.status_code == 401


def test_deleted_account_cannot_use_an_old_token(client):
    created = register(client)
    user_id = uuid.UUID(created.json()["user"]["id"])
    token = created.json()["token"]
    db = SessionLocal()
    try:
        db.delete(db.get(User, user_id))
        db.commit()
    finally:
        db.close()
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert response.json()["error"]["message"] == "This account no longer exists"


def _b64(value: dict) -> str:
    import base64
    import json

    raw = json.dumps(value, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
