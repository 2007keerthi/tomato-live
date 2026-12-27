"""Report whether PostgreSQL and Redis are answering."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.services.health import check_health

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    body = check_health()
    status_code = 200 if body["status"] == "ok" else 503
    return JSONResponse(status_code=status_code, content=body)
