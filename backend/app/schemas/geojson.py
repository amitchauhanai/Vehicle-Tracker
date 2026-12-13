from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.current_state import CameraStatus

OBSERVATION_NOTE = (
    "Each feature is placed at the fixed location of the CAMERA that currently sees the vehicle. "
    "It is NOT the vehicle's GPS position. Several vehicles seen by the same camera share the "
    "same coordinates."
)


class PointGeometry(BaseModel):
    type: Literal["Point"] = "Point"
    coordinates: List[float] = Field(
        ..., min_length=2, max_length=2, description="[longitude, latitude]  (GeoJSON order!)"
    )


# ------------------------------------------------------------- cameras

class CameraProperties(BaseModel):
    camera_id: str
    camera_name: str
    is_active: bool
    status: CameraStatus
    visible_count: int
    last_seen_at: Optional[datetime] = None


class CameraFeature(BaseModel):
    type: Literal["Feature"] = "Feature"
    id: str
    geometry: PointGeometry
    properties: CameraProperties


class CameraFeatureCollection(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: List[CameraFeature]


# ------------------------------------------------------------- observations

class ObservationProperties(BaseModel):
    position_type: Literal["camera_location"] = "camera_location"
    camera_id: str
    camera_name: str
    camera_latitude: float
    camera_longitude: float
    vehicle_class: str
    global_vehicle_id: Optional[str] = None
    local_track_id: str
    number_plate: Optional[str] = None
    confidence: float
    observed_at: datetime


class ObservationFeature(BaseModel):
    type: Literal["Feature"] = "Feature"
    id: str
    geometry: PointGeometry
    properties: ObservationProperties


class ObservationFeatureCollection(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    note: str = OBSERVATION_NOTE
    as_of: datetime
    freshness_timeout_seconds: int
    total_observations: int
    features: List[ObservationFeature]