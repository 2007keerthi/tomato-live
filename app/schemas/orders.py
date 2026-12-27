
"""Request and response schemas for customer orders."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.order import OrderStatus


class CreateOrderBody(BaseModel):
    restaurant_id: UUID

    delivery_address: str = Field(min_length=1, max_length=500)

    delivery_lat: float = Field(ge=-85.05, le=85.05)

    delivery_lng: float = Field(ge=-180, le=180)

    # Amount is stored in paise.
    total_amount: int = Field(gt=0)

    @field_validator("delivery_address", mode="before")
    @classmethod
    def clean_address(cls, value):
        if isinstance(value, str):
            value = value.strip()
        return value

    @field_validator("delivery_lat", "delivery_lng", mode="before")
    @classmethod
    def validate_coordinates(cls, value):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Coordinates must be numbers")
        return float(value)

    @field_validator("total_amount", mode="before")
    @classmethod
    def validate_amount(cls, value):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("Total amount must be an integer in paise")
        return value


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_id: UUID
    restaurant_id: UUID
    assigned_rider_id: UUID | None = None
    status: OrderStatus
    delivery_address: str
    delivery_lat: float
    delivery_lng: float
    total_amount: int
    created_at: datetime
    updated_at: datetime
    eta_minutes: int | None = None
