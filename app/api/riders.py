
"""Rider location and delivery offer APIs."""

from uuid import UUID

from fastapi import APIRouter

from app.api.deps import CurrentAuth, DbSession
from app.errors import ApiError
from app.models.user import UserRole
from app.schemas.riders import (
    RiderLocationBody,
    RiderLocationOut,
    RiderOffersOut,
    RiderOfferAcceptOut,
)
from app.services import riders as rider_service


router = APIRouter(
    prefix="/api/riders",
    tags=["riders"],
)


def check_rider_access(rider_id: UUID, auth: CurrentAuth):
    if auth.role != UserRole.rider or auth.id != rider_id:
        raise ApiError(
            403,
            "FORBIDDEN",
            "You can only access your own rider account",
        )


@router.post(
    "/{rider_id}/location",
    response_model=RiderLocationOut,
)
def update_location(
    rider_id: UUID,
    body: RiderLocationBody,
    db: DbSession,
    auth: CurrentAuth,
):
    check_rider_access(rider_id, auth)

    return rider_service.update_rider_location(
        db=db,
        rider_id=rider_id,
        lat=body.lat,
        lng=body.lng,
    )


@router.get(
    "/{rider_id}/offers",
    response_model=RiderOffersOut,
)
def get_offers(
    rider_id: UUID,
    db: DbSession,
    auth: CurrentAuth,
):
    check_rider_access(rider_id, auth)

    return rider_service.get_rider_offers(
        db=db,
        rider_id=rider_id,
    )


@router.post(
    "/{rider_id}/offers/{offer_id}/accept",
    response_model=RiderOfferAcceptOut,
)
def accept_offer(
    rider_id: UUID,
    offer_id: UUID,
    db: DbSession,
    auth: CurrentAuth,
):
    check_rider_access(rider_id, auth)

    return rider_service.accept_rider_offer(
        db=db,
        rider_id=rider_id,
        offer_id=offer_id,
    )
