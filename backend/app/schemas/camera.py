from datetime import datetime
from typing import Optional
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED_STREAM_SCHEMES = {"rtsp", "rtsps"}


def _check_stream_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme.lower() not in ALLOWED_STREAM_SCHEMES or not parsed.hostname:
        raise ValueError("source_url must be a valid rtsp:// or rtsps:// URL")
    return value


class CameraCreate(BaseModel):
    camera_id: str = Field(..., min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")
    camera_name: str = Field(..., min_length=1, max_length=120)
    source_url: str = Field(..., max_length=1024)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    is_active: bool = True

    @field_validator("camera_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("camera_name cannot be empty")
        return v

    @field_validator("source_url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        return _check_stream_url(v)


class CameraUpdate(BaseModel):
    camera_name: Optional[str] = Field(None, min_length=1, max_length=120)
    source_url: Optional[str] = Field(None, max_length=1024)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    is_active: Optional[bool] = None

    @field_validator("source_url")
    @classmethod
    def validate_url(cls, v: Optional[str]) -> Optional[str]:
        return _check_stream_url(v) if v is not None else v


class CameraRead(BaseModel):
    """What the outside world sees. Note: NO source_url here, on purpose."""

    model_config = ConfigDict(from_attributes=True)

    camera_id: str
    camera_name: str
    latitude: float
    longitude: float
    is_active: bool
    created_at: datetime
    last_seen_at: Optional[datetime] = None