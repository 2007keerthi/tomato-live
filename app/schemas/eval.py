"""Request and response schemas for evaluation actors."""
from typing import Annotated
from pydantic import BaseModel, Field, field_validator
class EvalLocation(BaseModel):
    lat: Annotated[float, Field(ge=-85.05, le=85.05)]
    lng: Annotated[float, Field(ge=-180, le=180)]
class EvalActorsRequest(BaseModel):
    riders: Annotated[int, Field(ge=0, le=100)] = 0
    restaurants: Annotated[int, Field(ge=0, le=100)] = 0
    customers: Annotated[int, Field(ge=0, le=100)] = 0
    near: EvalLocation
    rider_capacity: Annotated[int, Field(ge=1, le=20)] = 2
    @field_validator("riders", "restaurants", "customers", "rider_capacity", mode="before")
    @classmethod
    def require_integer(cls, value):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("Must be an integer")
        return value
class EvalActorOut(BaseModel):
    id: str
    role: str
    email: str
class EvalActorsResponse(BaseModel):
    actors: list[EvalActorOut]
