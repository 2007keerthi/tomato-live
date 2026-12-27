
"""Background worker for automatic rider dispatch."""

import logging
import time
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import and_, or_, select

from app.db import SessionLocal
from app.models.dispatch_job import DispatchJob, DispatchStatus
from app.models.order import Order, OrderStatus
from app.models.rider_offer import RiderOffer, OfferStatus
from app.models.user import Rider
from app.redis_client import client
from app.services.riders import LOCATION_KEY


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger(__name__)

LOCATION_MAX_AGE = timedelta(seconds=60)
OFFER_DURATION = timedelta(seconds=30)
JOB_LEASE = timedelta(seconds=60)
RETRY_DELAY = timedelta(seconds=15)
SEARCH_RADIUS_KM = 10
MAX_RIDERS_TO_SEARCH = 50


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def claim_next_job() -> UUID | None:
    """Claim one available dispatch job."""

    db = SessionLocal()

    try:
        now = utc_now()

        job = db.scalar(
            select(DispatchJob)
            .where(
                or_(
                    and_(
                        DispatchJob.status == DispatchStatus.pending,
                        DispatchJob.available_at <= now,
                    ),
                    and_(
                        DispatchJob.status == DispatchStatus.processing,
                        DispatchJob.available_at <= now,
                    ),
                )
            )
            .order_by(DispatchJob.available_at, DispatchJob.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )

        if job is None:
            return None

        job.status = DispatchStatus.processing
        job.attempts += 1
        job.available_at = now + JOB_LEASE

        job_id = job.id
        db.commit()

        logger.info("Claimed dispatch job %s", job_id)
        return job_id

    finally:
        db.close()


def get_nearby_rider_ids(order: Order) -> list[UUID]:
    """Get nearby rider IDs ordered by distance."""

    results = client.geosearch(
        LOCATION_KEY,
        longitude=order.delivery_lng,
        latitude=order.delivery_lat,
        radius=SEARCH_RADIUS_KM,
        unit="km",
        sort="ASC",
        count=MAX_RIDERS_TO_SEARCH,
        withdist=True,
    )

    rider_ids = []

    for member, _distance in results:
        try:
            rider_ids.append(UUID(str(member)))
        except ValueError:
            logger.warning("Ignoring invalid rider ID in Redis GEO")

    return rider_ids


def dispatch_job(job_id: UUID) -> None:
    """Offer an order to the nearest eligible rider."""

    db = SessionLocal()

    try:
        job = db.scalar(
            select(DispatchJob)
            .where(DispatchJob.id == job_id)
            .with_for_update()
        )

        if job is None or job.status != DispatchStatus.processing:
            return

        now = utc_now()
        order = db.get(Order, job.order_id)

        if order is None:
            job.status = DispatchStatus.failed
            job.last_error = "Order does not exist"
            job.processed_at = now
            db.commit()
            return

        # Dispatch is allowed for placed, accepted, and ready orders.
        if (
            order.assigned_rider_id is not None
            or order.status not in {
                OrderStatus.placed,
                OrderStatus.accepted,
                OrderStatus.ready,
            }
        ):
            job.status = DispatchStatus.completed
            job.processed_at = now
            job.last_error = None
            db.commit()
            return

        # Expire old pending offers.
        db.query(RiderOffer).filter(
            RiderOffer.order_id == order.id,
            RiderOffer.status == OfferStatus.pending,
            RiderOffer.expires_at <= now,
        ).update(
            {RiderOffer.status: OfferStatus.expired},
            synchronize_session=False,
        )

        # Wait for any active offer.
        active_offer = db.scalar(
            select(RiderOffer).where(
                RiderOffer.order_id == order.id,
                RiderOffer.status == OfferStatus.pending,
                RiderOffer.expires_at > now,
            )
        )

        if active_offer is not None:
            job.status = DispatchStatus.pending
            job.available_at = active_offer.expires_at
            job.attempts = 0
            db.commit()
            return

        nearby_ids = get_nearby_rider_ids(order)

        if not nearby_ids:
            job.status = DispatchStatus.pending
            job.available_at = now + RETRY_DELAY
            job.attempts = 0
            job.last_error = "No nearby riders currently available"
            db.commit()
            return

        cutoff = now - LOCATION_MAX_AGE

        riders = db.scalars(
            select(Rider).where(
                Rider.id.in_(nearby_ids),
                Rider.location_updated_at >= cutoff,
                Rider.slots_used < Rider.capacity,
            )
        ).all()

        rider_by_id = {rider.id: rider for rider in riders}

        # Never offer to a rider with an active offer for this order.
        unavailable_ids = set(
            db.scalars(
                select(RiderOffer.rider_id).where(
                    RiderOffer.order_id == order.id,
                    RiderOffer.status.in_([
                        OfferStatus.pending,
                        OfferStatus.accepted,
                    ]),
                )
            ).all()
        )

        # Prefer riders who have never received an offer.
        previously_offered_ids = set(
            db.scalars(
                select(RiderOffer.rider_id).where(
                    RiderOffer.order_id == order.id,
                )
            ).all()
        )

        selected_rider = None

        for rider_id in nearby_ids:
            rider = rider_by_id.get(rider_id)

            if (
                rider is not None
                and rider_id not in unavailable_ids
                and rider_id not in previously_offered_ids
            ):
                selected_rider = rider
                break

        # If all eligible riders were tried, retry an expired/rejected rider.
        if selected_rider is None:
            for rider_id in nearby_ids:
                rider = rider_by_id.get(rider_id)

                if rider is not None and rider_id not in unavailable_ids:
                    selected_rider = rider
                    break

        if selected_rider is None:
            job.status = DispatchStatus.pending
            job.available_at = now + RETRY_DELAY
            job.attempts = 0
            job.last_error = "No eligible riders currently available"
            db.commit()
            return

        offer = RiderOffer(
            order_id=order.id,
            rider_id=selected_rider.id,
            status=OfferStatus.pending,
            expires_at=now + OFFER_DURATION,
        )

        db.add(offer)

        job.status = DispatchStatus.pending
        job.available_at = offer.expires_at
        job.attempts = 0
        job.last_error = None

        db.commit()

        logger.info(
            "Created offer for order %s and rider %s",
            order.id,
            selected_rider.id,
        )

    finally:
        db.close()


def reschedule_failed_job(job_id: UUID, error: Exception) -> None:
    """Reschedule a job after an unexpected error."""

    db = SessionLocal()

    try:
        job = db.scalar(
            select(DispatchJob)
            .where(DispatchJob.id == job_id)
            .with_for_update()
        )

        if job is None or job.status != DispatchStatus.processing:
            return

        job.last_error = str(error)[:1000]
        job.status = DispatchStatus.pending
        job.available_at = utc_now() + RETRY_DELAY
        job.attempts = 0

        db.commit()

    finally:
        db.close()


def run_worker() -> None:
    """Continuously process dispatch jobs."""

    logger.info("Tomato Live dispatch worker started")

    while True:
        try:
            job_id = claim_next_job()

            if job_id is None:
                time.sleep(1)
                continue

            try:
                dispatch_job(job_id)
            except Exception as error:
                logger.exception("Dispatch job %s failed", job_id)
                reschedule_failed_job(job_id, error)

        except Exception:
            logger.exception("Worker encountered an unexpected error")
            time.sleep(2)


if __name__ == "__main__":
    try:
        run_worker()
    except KeyboardInterrupt:
        logger.info("Dispatch worker stopped")
