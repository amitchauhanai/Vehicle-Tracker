import logging
import time

from fastapi import FastAPI, Request

from app.errors import clean_request_id, new_request_id

request_logger = logging.getLogger("vehicle_tracking.requests")


def install_request_logging(app: FastAPI) -> None:
    """
    Gives every request an id (header X-Request-ID) and logs one line per request.
    We log only: method, path, status, time, client. Never headers, query strings or bodies,
    so API keys and RTSP passwords cannot end up in the logs.
    """

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        request_id = clean_request_id(request.headers.get("X-Request-ID")) or new_request_id()
        request.state.request_id = request_id
        started = time.perf_counter()
        client = request.client.host if request.client else "-"

        try:
            response = await call_next(request)
        except Exception:
            elapsed = (time.perf_counter() - started) * 1000
            request_logger.error(
                "%s %s -> 500 (%.1f ms) rid=%s client=%s",
                request.method, request.url.path, elapsed, request_id, client,
            )
            raise

        elapsed = (time.perf_counter() - started) * 1000
        response.headers["X-Request-ID"] = request_id
        level = logging.DEBUG if request.url.path == "/health" else logging.INFO
        request_logger.log(
            level,
            "%s %s -> %d (%.1f ms) rid=%s client=%s",
            request.method, request.url.path, response.status_code, elapsed, request_id, client,
        )
        return response