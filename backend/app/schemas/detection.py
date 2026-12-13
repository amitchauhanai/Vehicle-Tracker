from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class DetectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    detection_id: int
    snapshot_id: str
    camera_id: str
    local_track_id: str
    global_vehicle_id: Optional[str] = None
    vehicle_class: str
    number_plate: Optional[str] = None
    confidence: float
    observed_at: datetime


class DetectionPage(BaseModel):
    """One page of detection history."""

    total: int
    limit: int
    offset: int
    items: List[DetectionRead]