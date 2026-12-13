"""
One error format for the whole API:

    {"detail": "human readable message", "code": "machine_readable_code", "request_id": "abc123"}

Validation errors (422) also get an "errors" list with {"field", "message"}.
"""
import logging
import re
import uuid
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import (
    DisconnectionError,
    InterfaceError,
    OperationalError,
    SQLAlchemyError,
)
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("vehicle_tracking.errors")

STATUS_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    422: "validation_error",
    429: "too_many_requests",
    500: "internal_error",
    503: "service_unavailable",
}

_SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9._\-]{1,64}$")


class ApiError(HTTPException):
    """An HTTP error with its own machine-readable code (e.g. 'stale_snapshot')."""

    def __init__(self, status_code: int, code: str, detail: str, headers: Optional[dict] = None):
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.code = code


def new_request_id() -> str:
    return uuid.uuid4().hex[:12]


def clean_request_id(value: Optional[str]) -> Optional[str]:
    """Accept an X-Request-ID from the caller only if it is harmless (no newlines etc.)."""
    if value and _SAFE_REQUEST_ID.match(value):
        return value
    return None


def request_id_of(request: Request) -> str:
    request_id = getattr(request.state, "request_id", None)
    if request_id is None:
        request_id = new_request_id()
        request.state.request_id = request_id
    return request_id


def _body(request: Request, detail: str, code: str, **extra) -> dict:
    return {"detail": detail, "code": code, "request_id": request_id_of(request), **extra}


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    code = getattr(exc, "code", None) or STATUS_CODES.get(exc.status_code, "error")
    detail = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return JSONResponse(
        status_code=exc.status_code,
        content=_body(request, detail, code),
        headers=getattr(exc, "headers", None),
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = [
        {
            "field": ".".join(str(part) for part in error.get("loc", ())),
            "message": error.get("msg", "Invalid value"),
        }
        for error in exc.errors()
    ]  # we never echo the submitted value back (it could contain credentials)
    return JSONResponse(
        status_code=422,
        content=_body(request, "Request validation failed", "validation_error", errors=errors),
    )


async def database_exception_handler(request: Request, exc: SQLAlchemyError):
    request_id = request_id_of(request)
    logger.error(
        "Database error on %s %s (request %s): %s",
        request.method, request.url.path, request_id, type(exc).__name__, exc_info=exc,
    )
    if isinstance(exc, (OperationalError, InterfaceError, DisconnectionError, PoolTimeoutError)):
        return JSONResponse(
            status_code=503,
            content=_body(
                request,
                "The database is temporarily unavailable. Please try again shortly.",
                "database_unavailable",
            ),
            headers={"Retry-After": "5"},
        )
    return JSONResponse(
        status_code=500,
        content=_body(request, "A database error occurred.", "database_error"),
    )


async def unhandled_exception_handler(request: Request, exc: Exception):
    request_id = request_id_of(request)
    logger.error(
        "Unhandled error on %s %s (request %s)",
        request.method, request.url.path, request_id, exc_info=exc,
    )
    return JSONResponse(
        status_code=500,
        content=_body(request, "Internal server error", "internal_error"),
        headers={"X-Request-ID": request_id},
    )


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(SQLAlchemyError, database_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)