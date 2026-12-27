
"""Customer order creation and retrieval APIs."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status

from app.api.deps import CurrentAuth, DbSession, require_role
from app.errors import ApiError
from app.models.user import Rider, Restaurant, UserRole
from app.schemas.orders import CreateOrderBody, OrderOut
from app.security import AuthUser
from app.services import order_queries, orders as order_service
from app.services.eta import estimate_eta_minutes


router = APIRouter(
    prefix="/api/orders",
    tags=["orders"],
)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=OrderOut,
)
def create_order(
    body: CreateOrderBody,
    db: DbSession,
    customer: Annotated[
        AuthUser,
        Depends(require_role(UserRole.customer)),
    ],
    idempotency_key: Annotated[
        str,
        Header(alias="Idempotency-Key"),
    ],
) -> OrderOut:

    key = idempotency_key.strip()

    if not key or len(key) > 255:
        raise ApiError(
            400,
            "INVALID_IDEMPOTENCY_KEY",
            "Idempotency-Key must contain between 1 and 255 characters",
        )

    order = order_service.create_order(
        db=db,
        customer_id=customer.id,
        body=body,
        idempotency_key=key,
    )

    return OrderOut.model_validate(order)


@router.get(
    "/{order_id}",
    response_model=OrderOut,
    status_code=status.HTTP_200_OK,
)
def retrieve_order(
    order_id: UUID,
    db: DbSession,
    auth: CurrentAuth,
) -> OrderOut:

    order = order_queries.get_order(
        db=db,
        order_id=order_id,
        actor_id=auth.id,
        actor_role=auth.role,
    )

    result = OrderOut.model_validate(order)

    eta_minutes = None

    if order.assigned_rider_id:
        rider = db.get(Rider, order.assigned_rider_id)
        restaurant = db.get(Restaurant, order.restaurant_id)

        if rider:
            prep_minutes = restaurant.prep_minutes if restaurant else 0

            eta_minutes = estimate_eta_minutes(
                rider.location_lat,
                rider.location_lng,
                order.delivery_lat,
                order.delivery_lng,
                prep_minutes=prep_minutes,
            )

    return result.model_copy(
        update={"eta_minutes": eta_minutes}
    )
