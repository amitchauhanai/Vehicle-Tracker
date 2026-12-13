"""Builds the JSON messages that are pushed to the dashboards."""
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.schemas.analytics import CurrentAnalytics


def iso(moment: Optional[datetime]) -> Optional[str]:
    if moment is None:
        return None
    return moment.isoformat().replace("+00:00", "Z")


def snapshot_updated_message(
    camera_id: str,
    captured_at: datetime,
    vehicles: List[Dict[str, Any]],
    system_unique_vehicle_count: int,
) -> Dict[str, Any]:
    return {
        "event": "vehicle_snapshot_updated",
        "camera_id": camera_id,
        "captured_at": iso(captured_at),
        "visible_vehicle_count": len(vehicles),
        "system_unique_vehicle_count": system_unique_vehicle_count,
        "vehicles": vehicles,
    }


def count_updated_message(analytics: CurrentAnalytics) -> Dict[str, Any]:
    return {"event": "vehicle_count_updated", **analytics.model_dump(mode="json")}


def camera_status_message(
    camera_id: str,
    camera_name: str,
    status: str,
    previous_status: Optional[str],
    last_seen_at: Optional[datetime],
    as_of: datetime,
) -> Dict[str, Any]:
    return {
        "event": "camera_status_updated",
        "camera_id": camera_id,
        "camera_name": camera_name,
        "status": status,
        "previous_status": previous_status,
        "is_active": status != "inactive",
        "last_seen_at": iso(last_seen_at),
        "as_of": iso(as_of),
    }