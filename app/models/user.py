
"""People who can log in, plus the restaurant and rider rows tied to them."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Integer, Text, func
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class UserRole(str, enum.Enum):
    customer = "customer"
    restaurant = "restaurant"
    rider = "rider"
    admin = "admin"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    role: Mapped[UserRole] = mapped_column(
        SqlEnum(
            UserRole,
            name="user_role",
            native_enum=True,
            values_callable=lambda roles: [role.value for role in roles],
        ),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str | None] = mapped_column(Text, unique=True)
    password_hash: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class Restaurant(Base):
    """A restaurant logs in as a user. This row stores where the kitchen is."""

    __tablename__ = "restaurants"
    __table_args__ = (
        CheckConstraint("lat BETWEEN -90 AND 90", name="restaurants_lat_range"),
        CheckConstraint("lng BETWEEN -180 AND 180", name="restaurants_lng_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    prep_minutes: Mapped[int] = mapped_column(Integer, nullable=False, server_default="15")


class Rider(Base):
    """A rider logs in as a user. Stores capacity and latest location."""

    __tablename__ = "riders"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="riders_capacity_positive"),
        CheckConstraint("slots_used BETWEEN 0 AND capacity", name="rider_within_capacity"),
        CheckConstraint(
            "location_lat IS NULL OR location_lat BETWEEN -85.05112878 AND 85.05112878",
            name="riders_location_lat_range",
        ),
        CheckConstraint(
            "location_lng IS NULL OR location_lng BETWEEN -180 AND 180",
            name="riders_location_lng_range",
        ),
        CheckConstraint(
            "(location_lat IS NULL AND location_lng IS NULL) OR "
            "(location_lat IS NOT NULL AND location_lng IS NOT NULL)",
            name="riders_location_coordinates_together",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, server_default="2")
    slots_used: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    location_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    location_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    location_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
