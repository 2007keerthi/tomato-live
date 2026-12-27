
"""Request and response schemas for rider APIs."""

from pydantic import BaseModel, Field, field_validator


class RiderLocationBody(BaseModel):
    lat: float = Field(ge=-85.05112878, le=85.05112878)
    lng: float = Field(ge=-180, le=180)

    @field_validator("lat", "lng", mode="before")
    @classmethod
    def validate_coordinate(cls, value):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Coordinate must be a number")
        return float(value)


class RiderLocationOut(BaseModel):
    rider_id: str
    lat: float
    lng: float
    online: bool
    message: str


class RiderOfferItem(BaseModel):
    offer_id: str
    order_id: str


class RiderOffersOut(BaseModel):
    offers: list[RiderOfferItem]


class RiderOfferAcceptOut(BaseModel):
    offer_id: str
    order_id: str
    rider_id: str
    message: str
