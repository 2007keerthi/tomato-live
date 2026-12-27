
"""Tests for order status transitions and permissions."""

from datetime import datetime, timedelta, timezone

from app.db import SessionLocal
from app.models.rider_offer import RiderOffer, OfferStatus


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


def register(client, body):
    return client.post("/api/auth/register", json=body)


def setup_order(client):
    customer = register(client, CUSTOMER)
    restaurant = register(client, RESTAURANT)
    rider = register(client, RIDER)

    assert customer.status_code == 201
    assert restaurant.status_code == 201
    assert rider.status_code == 201

    customer_headers = {
        "Authorization": f"Bearer {customer.json()['token']}",
        "Idempotency-Key": "status-test-order",
    }

    order_body = {
        "restaurant_id": restaurant.json()["user"]["id"],
        "delivery_address": "MG Road, Bengaluru",
        "delivery_lat": 12.975,
        "delivery_lng": 77.605,
        "total_amount": 25000,
    }

    created = client.post(
        "/api/orders",
        json=order_body,
        headers=customer_headers,
    )

    assert created.status_code == 201

    return {
        "order_id": created.json()["id"],
        "customer": customer,
        "restaurant": restaurant,
        "rider": rider,
    }


def create_and_accept_offer(client, data):
    """Create a test offer and accept it through the rider API."""

    db = SessionLocal()

    try:
        offer = RiderOffer(
            order_id=data["order_id"],
            rider_id=data["rider"].json()["user"]["id"],
            status=OfferStatus.pending,
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=30),
        )

        db.add(offer)
        db.commit()
        db.refresh(offer)
        offer_id = str(offer.id)

    finally:
        db.close()

    response = client.post(
        f"/api/riders/{data['rider'].json()['user']['id']}/offers/{offer_id}/accept",
        headers={
            "Authorization": f"Bearer {data['rider'].json()['token']}"
        },
    )

    assert response.status_code == 200, response.text


def update_status(client, order_id, token, new_status):
    return client.post(
        f"/api/orders/{order_id}/status",
        json={"status": new_status},
        headers={"Authorization": f"Bearer {token}"},
    )


def test_restaurant_can_accept_and_prepare_order(client):
    data = setup_order(client)
    order_id = data["order_id"]
    token = data["restaurant"].json()["token"]

    accepted = update_status(client, order_id, token, "ACCEPTED")
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "ACCEPTED"

    ready = update_status(client, order_id, token, "READY")
    assert ready.status_code == 200
    assert ready.json()["status"] == "READY"


def test_rider_can_pick_up_and_deliver_order(client):
    data = setup_order(client)
    order_id = data["order_id"]

    restaurant_token = data["restaurant"].json()["token"]
    rider_token = data["rider"].json()["token"]

    accepted = update_status(client, order_id, restaurant_token, "ACCEPTED")
    assert accepted.status_code == 200

    create_and_accept_offer(client, data)

    ready = update_status(client, order_id, restaurant_token, "READY")
    assert ready.status_code == 200

    picked_up = update_status(client, order_id, rider_token, "PICKED_UP")
    assert picked_up.status_code == 200
    assert picked_up.json()["status"] == "PICKED_UP"

    delivered = update_status(client, order_id, rider_token, "DELIVERED")
    assert delivered.status_code == 200
    assert delivered.json()["status"] == "DELIVERED"


def test_customer_can_cancel_own_order(client):
    data = setup_order(client)

    token = data["customer"].json()["token"]

    cancelled = update_status(
        client, data["order_id"], token, "CANCELLED"
    )

    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"


def test_customer_cannot_update_order_to_accepted(client):
    data = setup_order(client)

    response = update_status(
        client,
        data["order_id"],
        data["customer"].json()["token"],
        "ACCEPTED",
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"


def test_restaurant_cannot_update_another_restaurants_order(client):
    data = setup_order(client)

    another_restaurant = register(
        client,
        {
            **RESTAURANT,
            "email": "another@example.com",
        },
    )
    assert another_restaurant.status_code == 201

    response = update_status(
        client,
        data["order_id"],
        another_restaurant.json()["token"],
        "ACCEPTED",
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_invalid_transition_is_rejected(client):
    data = setup_order(client)

    response = update_status(
        client,
        data["order_id"],
        data["restaurant"].json()["token"],
        "DELIVERED",
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"


def test_delivered_order_cannot_be_updated_again(client):
    data = setup_order(client)
    order_id = data["order_id"]

    restaurant_token = data["restaurant"].json()["token"]
    rider_token = data["rider"].json()["token"]

    accepted = update_status(client, order_id, restaurant_token, "ACCEPTED")
    assert accepted.status_code == 200

    create_and_accept_offer(client, data)

    ready = update_status(client, order_id, restaurant_token, "READY")
    assert ready.status_code == 200

    picked_up = update_status(client, order_id, rider_token, "PICKED_UP")
    assert picked_up.status_code == 200

    delivered = update_status(client, order_id, rider_token, "DELIVERED")
    assert delivered.status_code == 200

    again = update_status(client, order_id, rider_token, "PICKED_UP")

    assert again.status_code == 409
    assert again.json()["error"]["code"] == "ORDER_ALREADY_FINISHED"
