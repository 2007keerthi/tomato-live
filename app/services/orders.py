
"""Business logic for creating customer orders safely."""

import hashlib
import json

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models.dispatch_job import DispatchJob
from app.models.order import Order
from app.models.user import Restaurant
from app.schemas.orders import CreateOrderBody


def _request_hash(body: CreateOrderBody) -> str:
    """Create a consistent hash from the order details."""

    order_data = body.model_dump(mode="json")

    canonical_data = json.dumps(
        order_data,
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        canonical_data.encode("utf-8")
    ).hexdigest()


def _existing_order(
    db: Session,
    customer_id,
    idempotency_key: str,
    request_hash: str,
) -> Order | None:
    """Find an earlier request and check whether its details match."""

    order = db.scalar(
        select(Order).where(
            Order.customer_id == customer_id,
            Order.idempotency_key == idempotency_key,
        )
    )

    if order is None:
        return None

    if order.request_hash != request_hash:
        raise ApiError(
            409,
            "IDEMPOTENCY_CONFLICT",
            "This idempotency key was already used with different order details",
        )

    return order


def create_order(
    db: Session,
    customer_id,
    body: CreateOrderBody,
    idempotency_key: str,
) -> Order:
    """Create an order and its dispatch job atomically."""

    request_hash = _request_hash(body)

    existing = _existing_order(
        db,
        customer_id,
        idempotency_key,
        request_hash,
    )

    if existing is not None:
        return existing

    restaurant = db.get(Restaurant, body.restaurant_id)

    if restaurant is None:
        raise ApiError(
            404,
            "RESTAURANT_NOT_FOUND",
            "The requested restaurant does not exist",
        )

    order = Order(
        customer_id=customer_id,
        restaurant_id=body.restaurant_id,
        idempotency_key=idempotency_key,
        request_hash=request_hash,
        delivery_address=body.delivery_address,
        delivery_lat=body.delivery_lat,
        delivery_lng=body.delivery_lng,
        total_amount=body.total_amount,
    )

    try:
        with db.begin_nested():
            db.add(order)
            db.flush()

    except IntegrityError:
        existing = _existing_order(
            db,
            customer_id,
            idempotency_key,
            request_hash,
        )

        if existing is not None:
            return existing

        raise

    # Save the dispatch job in the same transaction as the order.
    dispatch_job = DispatchJob(
        order_id=order.id,
    )

    db.add(dispatch_job)

    # Both records are committed together.
    db.commit()
    db.refresh(order)

    return order
