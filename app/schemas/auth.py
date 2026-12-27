"""Shapes of auth requests and responses."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models.user import UserRole


def _strip(value: object) -> object:
    if isinstance(value, str):
        return value.strip()
    return value


def _as_number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Must be a number")
    return float(value)


def _as_int(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("Must be an integer")
    return value


class AccountBody(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=100)]
    email: EmailStr
    password: Annotated[str, Field(min_length=8)]

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        return _strip(value)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        # bcrypt ignores bytes after the first 72, so a longer password would silently weaken.
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Must be at most 72 bytes")
        return value


class CustomerRegister(AccountBody):
    role: Literal["customer"]


class RiderRegister(AccountBody):
    role: Literal["rider"]


class RestaurantRegister(AccountBody):
    role: Literal["restaurant"]
    lat: Annotated[float, Field(ge=-85.05, le=85.05)]
    lng: Annotated[float, Field(ge=-180, le=180)]
    prep_minutes: Annotated[int, Field(ge=1, le=180)] = 15

    @field_validator("lat", "lng", mode="before")
    @classmethod
    def number_fields(cls, value: object) -> float:
        return _as_number(value)

    @field_validator("prep_minutes", mode="before")
    @classmethod
    def int_fields(cls, value: object) -> int:
        return _as_int(value)


RegisterBody = Annotated[
    CustomerRegister | RiderRegister | RestaurantRegister,
    Field(discriminator="role"),
]


class LoginBody(BaseModel):
    email: EmailStr
    password: Annotated[str, Field(min_length=1)]

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value


class NewAdmin(AccountBody):
    """Used by the create-admin command. The register API does not accept this."""


class UserOut(BaseModel):
    id: UUID
    role: UserRole
    name: str
    email: str | None


class SessionOut(BaseModel):
    user: UserOut
    token: str
