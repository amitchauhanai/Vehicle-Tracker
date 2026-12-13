from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

LOCATION_NOTE = (
    "Coordinates are the fixed locations of the CAMERAS that observed this vehicle. "
    "They are NOT the vehicle's GPS position. This is a camera-to-camera observation "
    "history, not a road route."
)


class TrackingObservation(BaseModel):
    camera_id: str
    camera_name: str
    camera_latitude: float
    camera_longitude: float
    observed_at: datetime
    local_track_id: str


class CameraVisit(BaseModel):
    """Consecutive observations in the same camera, merged into one visit."""

    camera_id: str
    camera_name: str
    camera_latitude: float
    camera_longitude: float
    first_seen_at: datetime
    last_seen_at: datetime
    observation_count: int


class GlobalTrackingResponse(BaseModel):
    global_vehicle_id: str
    vehicle_class: str
    number_plate: Optional[str] = None
    total_observations: int
    truncated: bool
    location_note: str = LOCATION_NOTE
    camera_sequence: List[CameraVisit]
    observations: List[TrackingObservation]