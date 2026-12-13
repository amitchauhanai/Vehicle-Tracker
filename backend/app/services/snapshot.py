from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class SnapshotAck(BaseModel):
    """What the backend answers to the AI team after receiving a snapshot."""

    status: Literal["accepted", "duplicate"]
    camera_id: str
    snapshot_id: str
    captured_at: datetime
    visible_vehicle_count: int