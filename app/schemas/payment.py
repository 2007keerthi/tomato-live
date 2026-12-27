
"""Validation schemas for payment webhook events."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt


class PaymentData(BaseModel):
    """Payment details sent by the webhook."""

    model_config = ConfigDict(extra="forbid")

    order_id: UUID
    amount: StrictInt = Field(gt=0)


class PaymentWebhook(BaseModel):
    """Incoming payment webhook payload."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=255)
    type: Literal["payment.succeeded"]
    data: PaymentData
