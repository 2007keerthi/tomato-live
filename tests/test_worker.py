
"""Tests for automatic rider dispatch."""

import uuid
from datetime import datetime, timedelta, timezone

from app.db import SessionLocal
from app.models.dispatch_job import DispatchJob, DispatchStatus
from app.models.rider_offer import RiderOffer, OfferStatus
from app.redis_client import client as redis_client
from app.services.riders import LOCATION_KEY
from app.worker import claim_next_job, dispatch_job


def register(client_api, body):
    return client_api.post("/api/auth/register", json=body)


def create_rider(client_api, name, email, lat, lng):
    rider = register(client_api, {
        "role": "rider",
        "name": name,
        "email": email,
        "password": "correct-horse",
    })

    assert rider.status_code == 201

    rider_id = rider.json()["user"]["id"]

    response = client_api.post(
        f"/api/riders/{rider_id}/location",
        json={"lat": lat, "lng": lng},
        headers={"Authorization": f"Bearer {rider.json()['token']}"},
    )

    assert response.status_code == 200
    return rider_id


def create_order(client_api, suffix):
    customer = register(client_api, {
        "role": "customer",
        "name": "Test Customer",
        "email": f"customer_{suffix}@example.com",
        "password": "correct-horse",
    })

    restaurant = register(client_api, {
        "role": "restaurant",
        "name": "Test Restaurant",
        "email": f"restaurant_{suffix}@example.com",
        "password": "correct-horse",
        "lat": 12.97,
        "lng": 77.59,
    })

    assert customer.status_code == 201
    assert restaurant.status_code == 201

    response = client_api.post(
        "/api/orders",
        json={
            "restaurant_id": restaurant.json()["user"]["id"],
            "delivery_address": "MG Road, Bengaluru",
            "delivery_lat": 12.975,
            "delivery_lng": 77.605,
            "total_amount": 25000,
        },
        headers={
            "Authorization": f"Bearer {customer.json()['token']}",
            "Idempotency-Key": f"worker-order-{suffix}",
        },
    )

    assert response.status_code == 201
    return uuid.UUID(response.json()["id"])


def test_worker_creates_offer_for_nearby_rider(client):
    rider_id = create_rider(
        client, "Test Rider", "worker_rider@example.com",
        12.975, 77.605,
    )

    try:
        order_id = create_order(client, "first")

        job_id = claim_next_job()
        assert job_id is not None

        dispatch_job(job_id)

        db = SessionLocal()
        try:
            offer = db.query(RiderOffer).filter(
                RiderOffer.order_id == order_id,
                RiderOffer.rider_id == uuid.UUID(rider_id),
            ).one_or_none()

            job = db.get(DispatchJob, job_id)

            assert offer is not None
            assert offer.status == OfferStatus.pending
            assert job.status == DispatchStatus.pending
        finally:
            db.close()

    finally:
        redis_client.zrem(LOCATION_KEY, rider_id)


def test_worker_offers_order_to_next_rider_after_expiry(client):
    first_rider_id = create_rider(
        client, "First Rider", "first_worker_rider@example.com",
        12.975, 77.605,
    )

    second_rider_id = create_rider(
        client, "Second Rider", "second_worker_rider@example.com",
        12.976, 77.606,
    )

    try:
        order_id = create_order(client, "second")

        job_id = claim_next_job()
        assert job_id is not None
        dispatch_job(job_id)

        db = SessionLocal()
        try:
            first_offer = db.query(RiderOffer).filter(
                RiderOffer.order_id == order_id,
                RiderOffer.rider_id == uuid.UUID(first_rider_id),
            ).one()

            assert first_offer.status == OfferStatus.pending

            first_offer.expires_at = (
                datetime.now(timezone.utc) - timedelta(seconds=1)
            )

            job = db.get(DispatchJob, job_id)
            job.available_at = (
                datetime.now(timezone.utc) - timedelta(seconds=1)
            )
            db.commit()
        finally:
            db.close()

        next_job_id = claim_next_job()
        assert next_job_id == job_id
        dispatch_job(next_job_id)

        db = SessionLocal()
        try:
            first_offer = db.query(RiderOffer).filter(
                RiderOffer.order_id == order_id,
                RiderOffer.rider_id == uuid.UUID(first_rider_id),
            ).one()

            second_offer = db.query(RiderOffer).filter(
                RiderOffer.order_id == order_id,
                RiderOffer.rider_id == uuid.UUID(second_rider_id),
            ).one_or_none()

            assert first_offer.status == OfferStatus.expired
            assert second_offer is not None
            assert second_offer.status == OfferStatus.pending
        finally:
            db.close()

    finally:
        redis_client.zrem(LOCATION_KEY, first_rider_id)
        redis_client.zrem(LOCATION_KEY, second_rider_id)
