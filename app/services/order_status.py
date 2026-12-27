"""Order status transitions and permission checks."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models.order import Order, OrderStatus
from app.models.user import Rider, UserRole
from app.redis_client import publish_tracking_event


ALLOWED_TRANSITIONS = {
    UserRole.restaurant: {
        OrderStatus.placed: OrderStatus.accepted,
        OrderStatus.accepted: OrderStatus.ready,
    },
    UserRole.rider: {
        OrderStatus.ready: OrderStatus.picked_up,
        OrderStatus.picked_up: OrderStatus.delivered,
    },
}


def update_order_status(
    db: Session,
    order_id: UUID,
    actor_id: UUID,
    actor_role: UserRole,
    new_status: OrderStatus,
) -> Order:
    order = (
        db.query(Order)
        .filter(Order.id == order_id)
        .with_for_update()
        .first()
    )

    if order is None:
        raise ApiError(404, "ORDER_NOT_FOUND", "The requested order does not exist")

    if order.status in {OrderStatus.delivered, OrderStatus.cancelled}:
        raise ApiError(409, "ORDER_ALREADY_FINISHED", "This order is already finished")

    if new_status == OrderStatus.cancelled:
        if actor_role != UserRole.customer or order.customer_id != actor_id:
            raise ApiError(403, "FORBIDDEN", "Only the customer who placed the order can cancel it")

        if order.status not in {OrderStatus.placed, OrderStatus.accepted}:
            raise ApiError(409, "CANCELLATION_NOT_ALLOWED", "This order can no longer be cancelled")

    else:
        transitions = ALLOWED_TRANSITIONS.get(actor_role, {})

        if transitions.get(order.status) != new_status:
            raise ApiError(409, "INVALID_STATUS_TRANSITION", "This status change is not allowed")

        if actor_role == UserRole.restaurant and order.restaurant_id != actor_id:
            raise ApiError(403, "FORBIDDEN", "You can only update orders belonging to your restaurant")

        if actor_role == UserRole.rider and order.assigned_rider_id != actor_id:
            raise ApiError(403, "FORBIDDEN", "Only the assigned rider can update this order")

    if new_status in {OrderStatus.delivered, OrderStatus.cancelled}:
        if order.assigned_rider_id is not None:
            rider = (
                db.query(Rider)
                .filter(Rider.id == order.assigned_rider_id)
                .with_for_update()
                .first()
            )

            if rider is not None:
                rider.slots_used = max(0, rider.slots_used - 1)

    order.status = new_status

    db.commit()
    db.refresh(order)

    publish_tracking_event(
        order.id,
        "status_changed",
        {"status": order.status.value},
    )

    return order