
"""Business logic for rider locations and delivery offers."""

from datetime import datetime, timezone
from uuid import UUID

from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models.order import Order, OrderStatus
from app.models.rider_offer import RiderOffer, OfferStatus
from app.models.user import Rider
from app.redis_client import client, publish_tracking_event
from app.services.eta import estimate_eta_minutes


LOCATION_KEY = "riders:locations"


def update_rider_location(
    db: Session,
    rider_id: UUID,
    lat: float,
    lng: float,
) -> dict:
    rider = db.get(Rider, rider_id)

    if rider is None:
        raise ApiError(404, "RIDER_NOT_FOUND", "Rider does not exist")

    rider.location_lat = lat
    rider.location_lng = lng
    rider.location_updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(rider)

    try:
        client.geoadd(LOCATION_KEY, [lng, lat, str(rider_id)])
    except RedisError:
        raise ApiError(
            503,
            "LOCATION_SERVICE_UNAVAILABLE",
            "Location was saved, but Redis is temporarily unavailable",
        )

    active_orders = db.scalars(
        select(Order).where(
            Order.assigned_rider_id == rider_id,
            Order.status.notin_([
                OrderStatus.delivered,
                OrderStatus.cancelled,
            ]),
        )
    ).all()

    for order in active_orders:
        eta_minutes = estimate_eta_minutes(
            lat,
            lng,
            order.delivery_lat,
            order.delivery_lng,
        )

        publish_tracking_event(
            order.id,
            "rider_location",
            {
                "rider_id": str(rider_id),
                "lat": lat,
                "lng": lng,
                "updated_at": rider.location_updated_at.isoformat(),
                "eta_minutes": eta_minutes,
            },
        )

    return {
        "rider_id": str(rider_id),
        "lat": rider.location_lat,
        "lng": rider.location_lng,
        "online": True,
        "message": "Rider location updated successfully",
    }


def get_rider_offers(db: Session, rider_id: UUID) -> dict:
    now = datetime.now(timezone.utc)

    db.query(RiderOffer).filter(
        RiderOffer.rider_id == rider_id,
        RiderOffer.status == OfferStatus.pending,
        RiderOffer.expires_at <= now,
    ).update(
        {RiderOffer.status: OfferStatus.expired},
        synchronize_session=False,
    )

    db.commit()

    offers = db.scalars(
        select(RiderOffer).where(
            RiderOffer.rider_id == rider_id,
            RiderOffer.status == OfferStatus.pending,
            RiderOffer.expires_at > now,
        ).order_by(RiderOffer.created_at)
    ).all()

    return {
        "offers": [
            {
                "offer_id": str(offer.id),
                "order_id": str(offer.order_id),
            }
            for offer in offers
        ]
    }


def accept_rider_offer(
    db: Session,
    rider_id: UUID,
    offer_id: UUID,
) -> dict:
    offer = db.scalar(
        select(RiderOffer)
        .where(
            RiderOffer.id == offer_id,
            RiderOffer.rider_id == rider_id,
        )
        .with_for_update()
    )

    if offer is None:
        raise ApiError(404, "OFFER_NOT_FOUND", "Offer does not exist")

    now = datetime.now(timezone.utc)

    if offer.status != OfferStatus.pending:
        raise ApiError(409, "OFFER_NOT_AVAILABLE", "Offer is no longer available")

    if offer.expires_at <= now:
        offer.status = OfferStatus.expired
        db.commit()
        raise ApiError(409, "OFFER_EXPIRED", "This offer has expired")

    order = db.scalar(
        select(Order)
        .where(Order.id == offer.order_id)
        .with_for_update()
    )

    if order is None:
        raise ApiError(404, "ORDER_NOT_FOUND", "Order does not exist")

    rider = db.scalar(
        select(Rider)
        .where(Rider.id == rider_id)
        .with_for_update()
    )

    if rider is None:
        raise ApiError(404, "RIDER_NOT_FOUND", "Rider does not exist")

    if order.assigned_rider_id is not None:
        offer.status = OfferStatus.rejected
        db.commit()
        raise ApiError(409, "ORDER_ALREADY_ASSIGNED", "Another rider has accepted this order")

    if order.status not in {
        OrderStatus.placed,
        OrderStatus.accepted,
        OrderStatus.ready,
    }:
        raise ApiError(409, "ORDER_NOT_AVAILABLE", "Order is no longer available for assignment")

    if rider.slots_used >= rider.capacity:
        raise ApiError(409, "RIDER_CAPACITY_FULL", "You have reached your delivery capacity")

    rider.slots_used += 1
    order.assigned_rider_id = rider_id
    offer.status = OfferStatus.accepted

    db.query(RiderOffer).filter(
        RiderOffer.order_id == order.id,
        RiderOffer.id != offer.id,
        RiderOffer.status == OfferStatus.pending,
    ).update(
        {RiderOffer.status: OfferStatus.rejected},
        synchronize_session=False,
    )

    db.commit()

    publish_tracking_event(
        order.id,
        "rider_assigned",
        {"rider_id": str(rider_id)},
    )

    return {
        "offer_id": str(offer.id),
        "order_id": str(order.id),
        "rider_id": str(rider_id),
        "message": "Delivery offer accepted successfully",
    }
