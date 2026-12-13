import logging
import secrets
from typing import Optional

from fastapi import Depends, Request, Security
from fastapi.security import APIKeyHeader

from app.config import Settings, get_settings
from app.errors import ApiError

logger = logging.getLogger("vehicle_tracking.security")

# auto_error=False: we create our own error so it uses our error format.
# This also makes the "Authorize" button appear in Swagger (/docs).
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

WEAK_KEYS = {"", "change-me"}


def require_api_key(
    request: Request,
    api_key: Optional[str] = Security(api_key_header),
    settings: Settings = Depends(get_settings),
) -> None:
    """Protects the AI ingestion endpoint. The AI team sends the header  X-API-Key: <key>."""
    expected = settings.ingest_api_key
    valid = bool(api_key) and secrets.compare_digest(
        api_key.encode("utf-8"), expected.encode("utf-8")  # constant-time comparison
    )
    if not valid:
        client = request.client.host if request.client else "-"
        # never log the key that was sent
        logger.warning("Rejected ingestion request: missing or invalid API key (client %s)", client)
        raise ApiError(
            401, "unauthorized", "Missing or invalid API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )


def check_configuration(settings: Settings) -> None:
    """Called at startup. Refuses to run in production with a default or very short API key."""
    key = settings.ingest_api_key
    # "change-me-to-a-long-random-string" is the placeholder from .env.example, so it is weak too
    weak = key in WEAK_KEYS or key.startswith("change-me") or len(key) < 16
    if not weak:
        return
    if settings.environment.lower() == "production":
        raise RuntimeError(
            "INGEST_API_KEY is missing, default or too short (min 16 characters). "
            "Set a strong key in the environment before running in production."
        )
    logger.warning(
        "INGEST_API_KEY is weak or still the default. Fine for development, "
        "but set a strong key before deployment."
    )