from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.detection import Detection


class DetectionNotFoundError(Exception):
    """No detection with this id."""


class VehicleNotFoundError(Exception):
    """No detections exist for this global vehicle id."""


class InvalidFilterError(Exception):
    """A filter value is not acceptable (wrong time format, start after end, ...)."""


def normalize_plate(value: str) -> str:
    return "".join(ch for ch in value.upper() if ch.isalnum())


def _utc(value: Optional[datetime], name: str) -> Optional[datetime]:
    if value is None:
        return None
    if value.tzinfo is None:
        raise InvalidFilterError(
            f"{name} must include a timezone, e.g. 2026-12-11T10:30:00Z or 2026-12-11T16:00:00%2B05:30"
        )
    return value.astimezone(timezone.utc)


def search_detections(
    db: Session,
    *,
    camera_id: Optional[str] = None,
    vehicle_class: Optional[str] = None,
    number_plate: Optional[str] = None,
    global_vehicle_id: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[int, List[Detection]]:
    """Filtered, paginated history. Newest first. Returns (total_matching, rows)."""
    start_time = _utc(start_time, "start_time")
    end_time = _utc(end_time, "end_time")
    if start_time and end_time and start_time > end_time:
        raise InvalidFilterError("start_time must not be after end_time")

    conditions = []
    if camera_id:
        conditions.append(Detection.camera_id == camera_id)
    if vehicle_class:
        conditions.append(Detection.vehicle_class == vehicle_class)
    if number_plate:
        plate = normalize_plate(number_plate)
        if not plate:
            raise InvalidFilterError("number_plate must contain letters or digits")
        conditions.append(Detection.number_plate == plate)
    if global_vehicle_id:
        conditions.append(Detection.global_vehicle_id == global_vehicle_id)
    if start_time:
        conditions.append(Detection.observed_at >= start_time)
    if end_time:
        conditions.append(Detection.observed_at <= end_time)

    total = db.scalar(select(func.count()).select_from(Detection).where(*conditions)) or 0
    rows = db.scalars(
        select(Detection)
        .where(*conditions)
        .order_by(Detection.observed_at.desc(), Detection.detection_id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return total, list(rows)


def get_detection(db: Session, detection_id: int) -> Detection:
    detection = db.get(Detection, detection_id)
    if detection is None:
        raise DetectionNotFoundError(detection_id)
    return detection


def vehicle_history(
    db: Session,
    vehicle_id: str,
    start_time: Optional[datetime],
    end_time: Optional[datetime],
    limit: int,
    offset: int,
) -> Tuple[int, List[Detection]]:
    exists = db.scalar(
        select(func.count()).select_from(Detection).where(Detection.global_vehicle_id == vehicle_id)
    )
    if not exists:
        raise VehicleNotFoundError(vehicle_id)
    return search_detections(
        db,
        global_vehicle_id=vehicle_id,
        start_time=start_time,
        end_time=end_time,
        limit=limit,
        offset=offset,
    )