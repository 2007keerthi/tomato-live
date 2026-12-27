
"""Tests for payment webhook signature verification and idempotency."""

import hashlib
import hmac
import json
import time
import uuid

from app.db import SessionLocal
from app.models.payment import Payment


SECRET = "whsec_aiopen_r2_test"


def create_order(client):
    suffix = uuid.uuid4().hex[:12]

    customer = client.post(
        "/api/auth/register",
        json={
            "role": "customer",
            "name": "Payment Customer",
            "email": f"customer-{suffix}@example.com",
            "password": "correct-horse",
        },
    )

    restaurant = client.post(
        "/api/auth/register",
        json={
            "role": "restaurant",
            "name": "Payment Kitchen",
            "email": f"kitchen-{suffix}@example.com",
            "password": "correct-horse",
            "lat": 12.97,
            "lng": 77.59,
        },
    )

    assert customer.status_code == 201
    assert restaurant.status_code == 201

    body = {
        "restaurant_id": restaurant.json()["user"]["id"],
        "delivery_address": "MG Road, Bengaluru",
        "delivery_lat": 12.975,
        "delivery_lng": 77.605,
        "total_amount": 25000,
    }

    response = client.post(
        "/api/orders",
        json=body,
        headers={
            "Authorization": f"Bearer {customer.json()['token']}",
            "Idempotency-Key": str(uuid.uuid4()),
        },
    )

    assert response.status_code == 201
    return response.json()["id"]


def signed_headers(payload, timestamp=None):
    timestamp = timestamp or int(time.time())
    raw_body = json.dumps(payload, separators=(",", ":")).encode()

    signed_payload = str(timestamp).encode() + b"." + raw_body

    signature = hmac.new(
        SECRET.encode(),
        signed_payload,
        hashlib.sha256,
    ).hexdigest()

    return raw_body, {
        "Content-Type": "application/json",
        "X-Signature": f"t={timestamp},v1={signature}",
    }


def make_payload(order_id, event_id="evt_payment_001", amount=25000):
    return {
        "id": event_id,
        "type": "payment.succeeded",
        "data": {
            "order_id": order_id,
            "amount": amount,
        },
    }


def send_webhook(client, payload, timestamp=None):
    raw_body, headers = signed_headers(payload, timestamp)

    return client.post(
        "/api/payments/webhook",
        content=raw_body,
        headers=headers,
    )


def payment_count():
    db = SessionLocal()
    try:
        return db.query(Payment).count()
    finally:
        db.close()


def test_valid_payment_webhook_is_saved(client):
    order_id = create_order(client)
    response = send_webhook(client, make_payload(order_id))

    assert response.status_code == 200
    assert response.json() == {"received": True}
    assert payment_count() == 1


def test_invalid_signature_is_rejected(client):
    order_id = create_order(client)
    payload = make_payload(order_id)

    raw_body, headers = signed_headers(payload)
    headers["X-Signature"] = "t=123,v1=invalid"

    response = client.post(
        "/api/payments/webhook",
        content=raw_body,
        headers=headers,
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_signature"
    assert payment_count() == 0


def test_expired_signature_is_rejected(client):
    order_id = create_order(client)

    response = send_webhook(
        client,
        make_payload(order_id),
        timestamp=int(time.time()) - 600,
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_signature"
    assert payment_count() == 0


def test_duplicate_event_is_idempotent(client):
    order_id = create_order(client)
    payload = make_payload(order_id)

    first = send_webhook(client, payload)
    second = send_webhook(client, payload)

    assert first.status_code == 200
    assert second.status_code == 200
    assert payment_count() == 1


def test_reused_event_id_with_different_details_is_rejected(client):
    first_order = create_order(client)
    second_order = create_order(client)

    first = send_webhook(
        client,
        make_payload(first_order, "evt_reused"),
    )

    second = send_webhook(
        client,
        make_payload(second_order, "evt_reused"),
    )

    assert first.status_code == 200
    assert second.status_code == 409
    assert payment_count() == 1


def test_amount_mismatch_is_rejected(client):
    order_id = create_order(client)

    response = send_webhook(
        client,
        make_payload(order_id, amount=10000),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "amount_mismatch"
    assert payment_count() == 0


def test_unknown_order_is_rejected(client):
    response = send_webhook(
        client,
        make_payload(str(uuid.uuid4())),
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "order_not_found"
    assert payment_count() == 0


def test_second_payment_for_same_order_is_rejected(client):
    order_id = create_order(client)

    first = send_webhook(
        client,
        make_payload(order_id, "evt_first"),
    )

    second = send_webhook(
        client,
        make_payload(order_id, "evt_second"),
    )

    assert first.status_code == 200
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "already_paid"
    assert payment_count() == 1
