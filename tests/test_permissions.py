"""Role checks. These routes exist only in this test, not in the real API."""

import uuid

from fastapi import Depends
from fastapi.testclient import TestClient

from app.api.deps import require_role, require_self
from app.db import SessionLocal
from app.main import create_app
from app.models.user import UserRole
from app.schemas.auth import NewAdmin
from app.services.auth import create_admin


def _app():
    application = create_app()

    @application.get("/api/_test/admin-only")
    def admin_only(user=Depends(require_role(UserRole.admin))):
        return {"role": user.role.value}

    @application.get("/api/_test/accounts/{id}")
    def own_account(account=Depends(require_self)):
        return {"id": str(account.id)}

    return application


def _token(client, role, email):
    body = {"role": role, "name": "Tester", "email": email, "password": "correct-horse"}
    if role == "restaurant":
        body["lat"] = 12.9
        body["lng"] = 77.5
    response = client.post("/api/auth/register", json=body)
    assert response.status_code == 201, response.text
    return response.json()["token"], response.json()["user"]["id"]


def test_role_and_self_checks():
    client = TestClient(_app())
    customer_token, customer_id = _token(client, "customer", "customer@example.com")
    _token(client, "rider", "rider@example.com")

    db = SessionLocal()
    try:
        admin = create_admin(
            db,
            NewAdmin(name="Admin", email="admin@example.com", password="correct-horse"),
        )
    finally:
        db.close()
    login = client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "correct-horse"},
    )
    assert login.status_code == 200
    assert login.json()["user"]["id"] == str(admin.id)
    admin_token = login.json()["token"]

    forbidden = client.get("/api/_test/admin-only", headers={"Authorization": f"Bearer {customer_token}"})
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "FORBIDDEN"

    allowed = client.get("/api/_test/admin-only", headers={"Authorization": f"Bearer {admin_token}"})
    assert allowed.status_code == 200
    assert allowed.json() == {"role": "admin"}

    own = client.get(
        f"/api/_test/accounts/{customer_id}",
        headers={"Authorization": f"Bearer {customer_token}"},
    )
    assert own.status_code == 200

    other = client.get(
        f"/api/_test/accounts/{uuid.uuid4()}",
        headers={"Authorization": f"Bearer {customer_token}"},
    )
    assert other.status_code == 403
    assert other.json()["error"]["message"] == "You can only do this for your own account"

    malformed = client.get(
        "/api/_test/accounts/not-a-uuid",
        headers={"Authorization": f"Bearer {customer_token}"},
    )
    assert malformed.status_code == 400
    assert malformed.json()["error"]["code"] == "VALIDATION_ERROR"
