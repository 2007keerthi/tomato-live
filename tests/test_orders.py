
"""Tests for customer order creation and idempotency."""

import uuid
from concurrent.futures import ThreadPoolExecutor

from app.db import SessionLocal
from app.models.dispatch_job import DispatchJob, DispatchStatus
from app.models.order import Order


CUSTOMER = {
    "role": "customer",
    "name": "Asha Customer",
    "email": "asha@example.com",
    "password": "correct-horse",
}

RESTAURANT = {
    "role": "restaurant",
    "name": "Fresh Kitchen",
    "email": "kitchen@example.com",
    "password": "correct-horse",
    "lat": 12.97,
    "lng": 77.59,
}

RIDER = {
    "role": "rider",
    "name": "Ravi Rider",
    "email": "rider@example.com",
    "password": "correct-horse",
}

ORDER_BODY = {
    "delivery_address": "MG Road, Bengaluru",
    "delivery_lat": 12.975,
    "delivery_lng": 77.605,
    "total_amount": 25000,
}


def register(client, body):
    return client.post("/api/auth/register", json=body)


def setup_accounts(client):
    customer_response = register(client, CUSTOMER)
    restaurant_response = register(client, RESTAURANT)

    assert customer_response.status_code == 201
    assert restaurant_response.status_code == 201

    customer_token = customer_response.json()["token"]
    restaurant_id = restaurant_response.json()["user"]["id"]

    headers = {
        "Authorization": f"Bearer {customer_token}",
        "Idempotency-Key": "test-order-key-001",
    }

    body = {
        **ORDER_BODY,
        "restaurant_id": restaurant_id,
    }

    return headers, body


def test_customer_can_create_order(client):
    headers, body = setup_accounts(client)

    response = client.post(
        "/api/orders",
        json=body,
        headers=headers,
    )

    assert response.status_code == 201

    result = response.json()

    assert result["status"] == "PLACED"
    assert result["delivery_address"] == body["delivery_address"]
    assert result["total_amount"] == 25000
    assert result["customer_id"]
    assert result["restaurant_id"] == body["restaurant_id"]

    db = SessionLocal()
    try:
        job = db.query(DispatchJob).filter(
            DispatchJob.order_id == uuid.UUID(result["id"])
        ).one()

        assert job.status == DispatchStatus.pending
        assert job.attempts == 0
    finally:
        db.close()


def test_order_requires_authentication(client):
    _, body = setup_accounts(client)

    response = client.post(
        "/api/orders",
        json=body,
        headers={"Idempotency-Key": "auth-test-key"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_only_customer_can_create_order(client):
    register(client, RESTAURANT)
    rider_response = register(client, RIDER)

    assert rider_response.status_code == 201

    headers = {
        "Authorization": f"Bearer {rider_response.json()['token']}",
        "Idempotency-Key": "rider-order-key",
    }

    body = {
        **ORDER_BODY,
        "restaurant_id": str(uuid.uuid4()),
    }

    response = client.post(
        "/api/orders",
        json=body,
        headers=headers,
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_invalid_restaurant_is_rejected(client):
    customer_response = register(client, CUSTOMER)
    assert customer_response.status_code == 201

    headers = {
        "Authorization": f"Bearer {customer_response.json()['token']}",
        "Idempotency-Key": "invalid-restaurant-key",
    }

    body = {
        **ORDER_BODY,
        "restaurant_id": str(uuid.uuid4()),
    }

    response = client.post(
        "/api/orders",
        json=body,
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "RESTAURANT_NOT_FOUND"


def test_same_idempotency_key_returns_same_order(client):
    headers, body = setup_accounts(client)

    first = client.post("/api/orders", json=body, headers=headers)
    second = client.post("/api/orders", json=body, headers=headers)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]

    db = SessionLocal()
    try:
        order_id = uuid.UUID(first.json()["id"])

        orders = db.query(Order).filter(
            Order.id == order_id
        ).all()

        jobs = db.query(DispatchJob).filter(
            DispatchJob.order_id == order_id
        ).all()

        assert len(orders) == 1
        assert len(jobs) == 1
    finally:
        db.close()


def test_same_key_with_different_details_returns_conflict(client):
    headers, body = setup_accounts(client)

    first = client.post("/api/orders", json=body, headers=headers)
    assert first.status_code == 201

    changed_body = {
        **body,
        "delivery_address": "Indiranagar, Bengaluru",
    }

    second = client.post(
        "/api/orders",
        json=changed_body,
        headers=headers,
    )

    assert second.status_code == 409
    assert second.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_parallel_duplicate_requests_create_one_order(client):
    headers, body = setup_accounts(client)

    def send_order(_):
        return client.post(
            "/api/orders",
            json=body,
            headers=headers,
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(pool.map(send_order, range(8)))

    assert all(response.status_code == 201 for response in responses)

    order_ids = {
        response.json()["id"]
        for response in responses
    }

    assert len(order_ids) == 1

    db = SessionLocal()
    try:
        order_id = uuid.UUID(responses[0].json()["id"])

        orders = db.query(Order).filter(
            Order.id == order_id
        ).all()

        jobs = db.query(DispatchJob).filter(
            DispatchJob.order_id == order_id
        ).all()

        assert len(orders) == 1
        assert len(jobs) == 1
    finally:
        db.close()
