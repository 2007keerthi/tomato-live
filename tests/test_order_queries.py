
"""Tests for order retrieval and access permissions."""

import uuid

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


def register(client, body):
    return client.post("/api/auth/register", json=body)


def setup_order(client):
    customer = register(client, CUSTOMER)
    restaurant = register(client, RESTAURANT)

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
            "Idempotency-Key": "retrieval-test-key",
        },
    )

    assert response.status_code == 201

    return response.json(), customer, restaurant


def test_customer_can_retrieve_own_order(client):
    order, customer, _ = setup_order(client)

    response = client.get(
        f"/api/orders/{order['id']}",
        headers={
            "Authorization": f"Bearer {customer.json()['token']}"
        },
    )

    assert response.status_code == 200
    assert response.json()["id"] == order["id"]
    assert response.json()["status"] == "PLACED"


def test_restaurant_can_retrieve_own_order(client):
    order, _, restaurant = setup_order(client)

    response = client.get(
        f"/api/orders/{order['id']}",
        headers={
            "Authorization": f"Bearer {restaurant.json()['token']}"
        },
    )

    assert response.status_code == 200
    assert response.json()["id"] == order["id"]


def test_another_customer_cannot_retrieve_order(client):
    order, _, _ = setup_order(client)

    another = register(
        client,
        {
            **CUSTOMER,
            "email": "another@example.com",
        },
    )

    response = client.get(
        f"/api/orders/{order['id']}",
        headers={
            "Authorization": f"Bearer {another.json()['token']}"
        },
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_another_restaurant_cannot_retrieve_order(client):
    order, _, _ = setup_order(client)

    another = register(
        client,
        {
            **RESTAURANT,
            "email": "another-kitchen@example.com",
        },
    )

    response = client.get(
        f"/api/orders/{order['id']}",
        headers={
            "Authorization": f"Bearer {another.json()['token']}"
        },
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_missing_order_returns_404(client):
    customer = register(client, CUSTOMER)

    response = client.get(
        f"/api/orders/{uuid.uuid4()}",
        headers={
            "Authorization": f"Bearer {customer.json()['token']}"
        },
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ORDER_NOT_FOUND"


def test_order_retrieval_requires_authentication(client):
    order, _, _ = setup_order(client)

    response = client.get(f"/api/orders/{order['id']}")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"
