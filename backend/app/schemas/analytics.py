from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.current_state import CameraCount


class CameraSummary(BaseModel):
    total: int = Field(..., description="All registered cameras")
    active: int = Field(..., description="is_active = true (fresh + stale)")
    inactive: int = Field(..., description="Deactivated cameras")
    fresh: int = Field(..., description="Active cameras that sent data recently (counted)")
    stale: int = Field(..., description="Active cameras with old data OR no data at all (not counted)")


class CurrentAnalytics(BaseModel):
    as_of: datetime
    freshness_timeout_seconds: int
    total_vehicles: int = Field(..., description="Unique vehicles visible now (de-duplicated by global_vehicle_id)")
    total_camera_observations: int = Field(..., description="Raw sightings summed over fresh cameras")
    vehicles_by_class: Dict[str, int] = Field(..., description="Unique vehicles visible now, per class")
    cameras: CameraSummary
    per_camera_counts: List[CameraCount]


# ---------------- history ----------------

HISTORY_NOTE = (
    "A detection is one sighting of a vehicle in one snapshot. A vehicle that stays in view "
    "produces many detections, so detections measure camera activity, not the number of vehicles. "
    "unique_vehicles counts distinct AI-provided global_vehicle_id values. Vehicles without a "
    "global id cannot be de-duplicated over time; they appear only in unidentified_detections."
)


class HistoryTotals(BaseModel):
    detections: int
    unique_vehicles: int
    unidentified_detections: int


class ClassStats(BaseModel):
    vehicle_class: str
    detections: int
    unique_vehicles: int


class CameraStats(BaseModel):
    camera_id: str
    camera_name: str
    detections: int
    unique_vehicles: int


class TimelinePoint(BaseModel):
    bucket_start: datetime
    detections: int
    unique_vehicles: int


class HistoryAnalytics(BaseModel):
    start_time: datetime
    end_time: datetime
    interval: Literal["hour", "day"]
    camera_id: Optional[str] = None
    vehicle_class: Optional[str] = None
    totals: HistoryTotals
    by_class: List[ClassStats]
    by_camera: List[CameraStats]
    timeline: List[TimelinePoint]
    note: str = HISTORY_NOTE