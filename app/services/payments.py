
"""Payment webhook signature verification and processing."""

import hashlib
import hmac
import json
import time

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.errors import ApiError
from app.models.order import Order
from app.models.payment import Payment
from app.schemas.payment import PaymentWebhook


SIGNATURE_TOLERANCE_SECONDS = 300


def verify_webhook_signature(raw_body: bytes, signature_header: str) -> None:
    """Verify the timestamped HMAC-SHA256 webhook signature."""

    try:
        parts = {}
        for item in signature_header.split(","):
            key, value = item.strip().split("=", 1)
            if key in parts:
                raise ValueError("Duplicate signature field")
            parts[key] = value

        timestamp_text = parts["t"]
        supplied_signature = parts["v1"]

        if not timestamp_text.isdigit() or len(supplied_signature) != 64:
            raise ValueError("Invalid signature format")

        timestamp = int(timestamp_text)
        if abs(int(time.time()) - timestamp) > SIGNATURE_TOLERANCE_SECONDS:
            raise ValueError("Expired signature")

    except (ValueError, KeyError):
        raise ApiError(400, "invalid_signature", "Invalid webhook signature") from None

    signed_payload = timestamp_text.encode() + b"." + raw_body
    expected_signature = hmac.new(
        settings.payment_webhook_secret.encode(),
        signed_payload,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected_signature, supplied_signature):
        raise ApiError(400, "invalid_signature", "Invalid webhook signature")


def process_payment_webhook(
    db: Session,
    raw_body: bytes,
    signature_header: str,
) -> dict[str, bool]:
    """Verify and store a successful payment event exactly once."""

    verify_webhook_signature(raw_body, signature_header)

    try:
        payload = PaymentWebhook.model_validate_json(raw_body)
    except ValidationError:
        raise ApiError(400, "invalid_payload", "Invalid payment event payload") from None

    existing_event = db.scalar(
        select(Payment).where(Payment.event_id == payload.id)
    )

    if existing_event is not None:
        if (
            existing_event.order_id == payload.data.order_id
            and existing_event.amount == payload.data.amount
        ):
            return {"received": True}

        raise ApiError(409, "event_conflict", "Event ID was already used")

    order = db.scalar(
        select(Order)
        .where(Order.id == payload.data.order_id)
        .with_for_update()
    )

    if order is None:
        raise ApiError(404, "order_not_found", "Order not found")

    if order.total_amount != payload.data.amount:
        raise ApiError(400, "amount_mismatch", "Payment amount does not match order")

    existing_payment = db.scalar(
        select(Payment).where(Payment.order_id == order.id)
    )

    if existing_payment is not None:
        raise ApiError(409, "already_paid", "Order already has a successful payment")

    payment = Payment(
        event_id=payload.id,
        order_id=order.id,
        amount=payload.data.amount,
        status="succeeded",
    )

    try:
        db.add(payment)
        db.commit()
    except IntegrityError:
        db.rollback()

        existing_event = db.scalar(
            select(Payment).where(Payment.event_id == payload.id)
        )
        if (
            existing_event is not None
            and existing_event.order_id == payload.data.order_id
            and existing_event.amount == payload.data.amount
        ):
            return {"received": True}

        raise ApiError(409, "payment_conflict", "Payment was already processed") from None

    return {"received": True}
