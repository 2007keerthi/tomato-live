
"""Database model for customer orders."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum as SqlEnum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class OrderStatus(str, enum.Enum):
    placed = "PLACED"
    accepted = "ACCEPTED"
    ready = "READY"
    picked_up = "PICKED_UP"
    delivered = "DELIVERED"
    cancelled = "CANCELLED"


class Order(Base):
    __tablename__ = "orders"

    __table_args__ = (
        UniqueConstraint(
            "customer_id",
            "idempotency_key",
            name="uq_orders_customer_idempotency_key",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )

    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    restaurant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("restaurants.id"),
        nullable=False,
        index=True,
    )

    assigned_rider_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("riders.id"),
        nullable=True,
        index=True,
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    request_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    status: Mapped[OrderStatus] = mapped_column(
        SqlEnum(
            OrderStatus,
            name="order_status",
            native_enum=True,
            values_callable=lambda statuses: [
                status.value for status in statuses
            ],
            create_type=False,
        ),
        nullable=False,
        default=OrderStatus.placed,
        server_default="PLACED",
    )

    delivery_address: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    delivery_lat: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    delivery_lng: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    total_amount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
