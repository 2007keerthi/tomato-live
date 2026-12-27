
"""Payment webhook API endpoint."""

from fastapi import APIRouter, Header, Request

from app.api.deps import DbSession
from app.services.payments import process_payment_webhook

router = APIRouter(prefix="/api/payments", tags=["payments"])


@router.post("/webhook")
async def payment_webhook(
    request: Request,
    db: DbSession,
    signature: str = Header(alias="X-Signature"),
) -> dict[str, bool]:
    """Receive and verify payment provider webhook events."""

    raw_body = await request.body()

    return process_payment_webhook(
        db=db,
        raw_body=raw_body,
        signature_header=signature,
    )
