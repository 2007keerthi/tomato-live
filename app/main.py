"""FastAPI application entry point and shared error handling."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import (
    auth,
    eval,
    health,
    orders,
    order_status,
    payments,
    riders,
    tracking,
)
from app.errors import ApiError


def create_app() -> FastAPI:
    """Create and configure the Tomato Live API application."""

    application = FastAPI(
        title="Tomato Live",
        version="0.1.0",
    )

    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(orders.router)
    application.include_router(order_status.router)
    application.include_router(riders.router)
    application.include_router(tracking.router)
    application.include_router(eval.router)
    application.include_router(payments.router)

    @application.exception_handler(ApiError)
    async def handle_api_error(
        request: Request,
        exc: ApiError,
    ) -> JSONResponse:
        headers = {}
        if exc.status == 401:
            headers["WWW-Authenticate"] = "Bearer"

        return JSONResponse(
            status_code=exc.status,
            headers=headers,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        details = []

        for error in exc.errors():
            location = error.get("loc", ())
            path = str(location[-1]) if location else "body"

            details.append(
                {
                    "path": path,
                    "message": error.get("msg", "Invalid value"),
                }
            )

        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Request validation failed",
                    "details": details,
                }
            },
        )

    @application.exception_handler(StarletteHTTPException)
    async def handle_http_error(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        if exc.status_code == 404:
            code = "NOT_FOUND"
            message = f"No route for {request.method} {request.url.path}"
        else:
            code = "HTTP_ERROR"
            message = str(exc.detail)

        return JSONResponse(
            status_code=exc.status_code,
            headers=exc.headers,
            content={
                "error": {
                    "code": code,
                    "message": message,
                    "details": [],
                }
            },
        )

    return application


app = create_app()
application = app