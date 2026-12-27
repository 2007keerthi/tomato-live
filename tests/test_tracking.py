
"""Tests for live order tracking."""

from fastapi.responses import Response

import app.api.tracking as tracking
from tests.test_order_queries import setup_order


def test_customer_can_access_tracking(client, monkeypatch):
    class SnapshotResponse(Response):
        def __init__(self, content, media_type=None, headers=None):
            first_event = next(content)
            content.close()
            super().__init__(
                content=first_event,
                media_type=media_type,
                headers=headers,
            )

    monkeypatch.setattr(tracking, "StreamingResponse", SnapshotResponse)

    order, customer, _ = setup_order(client)

    response = client.get(
        f"/api/orders/{order['id']}/track",
        headers={
            "Authorization": f"Bearer {customer.json()['token']}"
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "event: snapshot" in response.text
    assert order["id"] in response.text


def test_another_customer_cannot_track_order(client):
    order, _, _ = setup_order(client)

    another = client.post(
        "/api/auth/register",
        json={
            "role": "customer",
            "name": "Another Customer",
            "email": "another-tracker@example.com",
            "password": "correct-horse",
        },
    )

    response = client.get(
        f"/api/orders/{order['id']}/track",
        headers={
            "Authorization": f"Bearer {another.json()['token']}"
        },
    )

    assert response.status_code == 403


def test_tracking_requires_authentication(client):
    order, _, _ = setup_order(client)

    response = client.get(
        f"/api/orders/{order['id']}/track"
    )

    assert response.status_code == 401
