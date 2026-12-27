
"""Database model for rider delivery offers."""

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class OfferStatus(str, enum.Enum):
    pending = "pending"
    accepted = "accepted"
    expired = "expired"
    rejected = "rejected"


class RiderOffer(Base):
    __tablename__ = "rider_offers"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("orders.id"),
        nullable=False,
        index=True,
    )

    rider_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("riders.id"),
        nullable=False,
        index=True,
    )

    status: Mapped[OfferStatus] = mapped_column(
        SqlEnum(OfferStatus, name="offerstatus"),
        nullable=False,
        default=OfferStatus.pending,
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
