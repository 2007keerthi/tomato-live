
"""Business logic for retrieving orders with access control."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models.order import Order
from app.models.user import UserRole


def get_order(
    db: Session,
    order_id: UUID,
    actor_id: UUID,
    actor_role: UserRole,
) -> Order:
    """Retrieve an order only when the user has permission."""

    order = db.get(Order, order_id)

    if order is None:
        raise ApiError(
            404,
            "ORDER_NOT_FOUND",
            "The requested order does not exist",
        )

    # Admins can view all orders.
    if actor_role == UserRole.admin:
        return order

    # Customers can view only their own orders.
    if actor_role == UserRole.customer:
        if order.customer_id == actor_id:
            return order

    # Restaurants can view only orders belonging to them.
    if actor_role == UserRole.restaurant:
        if order.restaurant_id == actor_id:
            return order

    raise ApiError(
        403,
        "FORBIDDEN",
        "You do not have permission to view this order",
    )
