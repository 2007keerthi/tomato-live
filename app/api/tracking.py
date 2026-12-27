
"""Live order tracking using Server-Sent Events."""

import json
import time
from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from redis.exceptions import RedisError

from app.api.deps import CurrentAuth, DbSession
from app.errors import ApiError
from app.models.order import Order
from app.models.user import Rider, Restaurant, UserRole
from app.redis_client import client
from app.services.eta import estimate_eta_minutes


router = APIRouter(prefix="/api/orders", tags=["tracking"])


@router.get("/{order_id}/track")
def track_order(
    order_id: UUID,
    db: DbSession,
    auth: CurrentAuth,
):
    order = db.get(Order, order_id)

    if order is None:
        raise ApiError(404, "ORDER_NOT_FOUND", "Order does not exist")

    allowed = (
        auth.role == UserRole.admin
        or (
            auth.role == UserRole.customer
            and order.customer_id == auth.id
        )
        or (
            auth.role == UserRole.restaurant
            and order.restaurant_id == auth.id
        )
        or (
            auth.role == UserRole.rider
            and order.assigned_rider_id == auth.id
        )
    )

    if not allowed:
        raise ApiError(403, "FORBIDDEN", "You cannot track this order")

    restaurant = db.get(Restaurant, order.restaurant_id)
    prep_minutes = restaurant.prep_minutes if restaurant else 0

    rider_data = None
    eta_minutes = None

    if order.assigned_rider_id:
        rider = db.get(Rider, order.assigned_rider_id)

        if rider:
            eta_minutes = estimate_eta_minutes(
                rider.location_lat,
                rider.location_lng,
                order.delivery_lat,
                order.delivery_lng,
                prep_minutes=prep_minutes,
            )

            rider_data = {
                "rider_id": str(rider.id),
                "lat": rider.location_lat,
                "lng": rider.location_lng,
                "location_updated_at": (
                    rider.location_updated_at.isoformat()
                    if rider.location_updated_at else None
                ),
            }

    snapshot = {
        "order_id": str(order.id),
        "status": order.status.value,
        "assigned_rider_id": (
            str(order.assigned_rider_id)
            if order.assigned_rider_id else None
        ),
        "rider": rider_data,
        "eta_minutes": eta_minutes,
    }

    channel = f"orders:{order_id}:tracking"
    pubsub = client.pubsub()

    try:
        pubsub.subscribe(channel)
    except RedisError:
        pubsub.close()
        raise ApiError(
            503,
            "TRACKING_UNAVAILABLE",
            "Live tracking is temporarily unavailable",
        )

    def event_stream():
        last_heartbeat = time.monotonic()

        try:
            yield f"event: snapshot\ndata: {json.dumps(snapshot)}\n\n"

            while True:
                message = pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=1.0,
                )

                if message and message.get("type") == "message":
                    yield (
                        "event: update\n"
                        f"data: {message['data']}\n\n"
                    )

                if time.monotonic() - last_heartbeat >= 15:
                    yield ": heartbeat\n\n"
                    last_heartbeat = time.monotonic()

        finally:
            pubsub.close()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
