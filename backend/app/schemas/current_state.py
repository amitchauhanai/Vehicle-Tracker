from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

CameraStatus = Literal["fresh", "stale", "no_data", "inactive"]


class CameraCount(BaseModel):
    camera_id: str
    camera_name: str
    status: CameraStatus = Field(
        ...,
        description=(
            "fresh = sent data recently (counted); stale = active but silent for too long "
            "(NOT counted); no_data = active but never sent a snapshot (NOT counted); "
            "inactive = deactivated (NOT counted)"
        ),
    )
    visible_count: int = Field(..., description="Vehicles visible now. 0 unless status is fresh.")
    last_seen_at: Optional[datetime] = None


class CurrentVehicle(BaseModel):
    global_vehicle_id: Optional[str] = Field(
        None, description="Set by the AI. null means: not identified across cameras."
    )
    local_track_id: Optional[str] = Field(
        None, description="Only filled when global_vehicle_id is null (camera-local vehicle)."
    )
    vehicle_class: str
    number_plate: Optional[str] = None
    observed_cameras: List[str]
    last_seen_at: datetime


class CurrentVehiclesResponse(BaseModel):
    as_of: datetime
    freshness_timeout_seconds: int
    total_vehicles: int = Field(
        ..., description="Globally de-duplicated count: one per global_vehicle_id, "
                         "plus one per unidentified camera-local vehicle."
    )
    total_camera_observations: int = Field(
        ..., description="Raw number of vehicle sightings summed over all counted cameras."
    )
    per_camera_counts: List[CameraCount]
    vehicles: List[CurrentVehicle]