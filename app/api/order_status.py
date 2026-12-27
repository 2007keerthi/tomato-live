
"""API endpoint for updating order status."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel

from app.api.deps import CurrentAuth, DbSession
from app.models.order import OrderStatus
from app.schemas.orders import OrderOut
from app.services import order_status as order_status_service


router = APIRouter(
    prefix="/api/orders",
    tags=["order status"],
)


class UpdateOrderStatusBody(BaseModel):
    status: OrderStatus


@router.post(
    "/{order_id}/status",
    response_model=OrderOut,
    status_code=status.HTTP_200_OK,
)
def update_status(
    order_id: UUID,
    body: UpdateOrderStatusBody,
    db: DbSession,
    auth: CurrentAuth,
) -> OrderOut:
    order = order_status_service.update_order_status(
        db=db,
        order_id=order_id,
        actor_id=auth.id,
        actor_role=auth.role,
        new_status=body.status,
    )

    return OrderOut.model_validate(order)
