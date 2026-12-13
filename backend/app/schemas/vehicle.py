from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class VehicleClass(str, Enum):
    car = "car"
    bus = "bus"
    truck = "truck"
    motorcycle = "motorcycle"
    bicycle = "bicycle"
    auto_rickshaw = "auto_rickshaw"
    other = "other"


class VehicleObservationIn(BaseModel):
    """One vehicle inside a snapshot, as sent by the AI team."""

    local_track_id: str = Field(..., min_length=1, max_length=128)
    global_vehicle_id: Optional[str] = Field(None, min_length=1, max_length=128)
    vehicle_class: VehicleClass
    number_plate: Optional[str] = Field(None, max_length=32)
    confidence: float = Field(..., ge=0, le=1)

    @field_validator("vehicle_class", mode="before")
    @classmethod
    def normalize_class(cls, v):
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("number_plate")
    @classmethod
    def normalize_plate(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = "".join(ch for ch in v.upper() if ch.isalnum())
        return cleaned or None


class SnapshotIn(BaseModel):
    """A full picture of what ONE camera sees at one moment."""

    snapshot_id: str = Field(..., min_length=1, max_length=128)
    captured_at: datetime
    vehicles: List[VehicleObservationIn]

    @field_validator("captured_at")
    @classmethod
    def must_have_timezone(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("captured_at must include a timezone, e.g. 2026-12-11T10:30:00Z")
        return v.astimezone(timezone.utc)

    @model_validator(mode="after")
    def no_duplicate_tracks(self):
        seen = set()
        for vehicle in self.vehicles:
            if vehicle.local_track_id in seen:
                raise ValueError(f"Duplicate local_track_id in snapshot: {vehicle.local_track_id}")
            seen.add(vehicle.local_track_id)
        return self