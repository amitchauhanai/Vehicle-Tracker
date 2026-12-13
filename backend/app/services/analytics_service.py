from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.models.camera import Camera
from app.models.detection import Detection
from app.models.types import utcnow
from app.schemas.analytics import (
    CameraStats,
    CameraSummary,
    ClassStats,
    CurrentAnalytics,
    HistoryAnalytics,
    HistoryTotals,
    TimelinePoint,
)
from app.schemas.vehicle import VehicleClass
from app.services.camera_service import CameraNotFoundError
from app.services.detection_service import InvalidFilterError, _utc
from app.services.vehicle_service import compute_current_state

MAX_TIMELINE_BUCKETS = 1000
DEFAULT_RANGE = timedelta(hours=24)


# ---------------------------------------------------------------- current

def current_analytics(db: Session, now: Optional[datetime] = None) -> CurrentAnalytics:
    state = compute_current_state(db, now=now)

    by_class: Dict[str, int] = {c.value: 0 for c in VehicleClass}  # every class, even if 0
    for vehicle in state.vehicles:
        by_class[vehicle.vehicle_class] = by_class.get(vehicle.vehicle_class, 0) + 1

    status = Counter(c.status for c in state.per_camera_counts)
    cameras = CameraSummary(
        total=len(state.per_camera_counts),
        active=status["fresh"] + status["stale"] + status["no_data"],
        inactive=status["inactive"],
        fresh=status["fresh"],
        stale=status["stale"] + status["no_data"],
    )

    return CurrentAnalytics(
        as_of=state.as_of,
        freshness_timeout_seconds=state.freshness_timeout_seconds,
        total_vehicles=state.total_vehicles,
        total_camera_observations=state.total_camera_observations,
        vehicles_by_class=by_class,
        cameras=cameras,
        per_camera_counts=state.per_camera_counts,
    )


# ---------------------------------------------------------------- history

def _bucket_expression(db: Session, interval: str):
    """SQL that cuts a timestamp down to the start of its hour/day (works on SQLite and PostgreSQL)."""
    if db.get_bind().dialect.name == "postgresql":
        return func.date_trunc(interval, Detection.observed_at)
    pattern = "%Y-%m-%d %H:00:00" if interval == "hour" else "%Y-%m-%d 00:00:00"
    return func.strftime(pattern, Detection.observed_at)


def _bucket_to_datetime(value) -> datetime:
    if isinstance(value, str):
        value = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    return value.replace(tzinfo=timezone.utc)


def _floor(moment: datetime, interval: str) -> datetime:
    moment = moment.replace(minute=0, second=0, microsecond=0)
    return moment.replace(hour=0) if interval == "day" else moment


def history_analytics(
    db: Session,
    *,
    start_time: Optional[datetime],
    end_time: Optional[datetime],
    camera_id: Optional[str],
    vehicle_class: Optional[str],
    interval: str,
) -> HistoryAnalytics:
    # 1. Work out the time window (default: the last 24 hours)
    start_time = _utc(start_time, "start_time")
    end_time = _utc(end_time, "end_time")
    if end_time is None:
        end_time = utcnow() if start_time is None else max(utcnow(), start_time)
    if start_time is None:
        start_time = end_time - DEFAULT_RANGE
    if start_time > end_time:
        raise InvalidFilterError("start_time must not be after end_time")

    step = timedelta(hours=1) if interval == "hour" else timedelta(days=1)
    first_bucket = _floor(start_time, interval)
    bucket_count = int((_floor(end_time, interval) - first_bucket) / step) + 1
    if bucket_count > MAX_TIMELINE_BUCKETS:
        raise InvalidFilterError(
            f"Time range is too large for interval '{interval}' "
            f"({bucket_count} buckets, maximum {MAX_TIMELINE_BUCKETS}). Use a shorter range or interval=day."
        )

    if camera_id is not None and db.get(Camera, camera_id) is None:
        raise CameraNotFoundError(camera_id)

    conditions = [Detection.observed_at >= start_time, Detection.observed_at <= end_time]
    if camera_id:
        conditions.append(Detection.camera_id == camera_id)
    if vehicle_class:
        conditions.append(Detection.vehicle_class == vehicle_class)

    unique_vehicles = func.count(distinct(Detection.global_vehicle_id))  # NULLs are ignored
    identified = func.count(Detection.global_vehicle_id)

    # 2. Totals
    total_rows, unique_total, identified_rows = db.execute(
        select(func.count(), unique_vehicles, identified).where(*conditions)
    ).one()
    totals = HistoryTotals(
        detections=total_rows,
        unique_vehicles=unique_total,
        unidentified_detections=total_rows - identified_rows,
    )

    # 3. By class
    by_class = [
        ClassStats(vehicle_class=cls, detections=n, unique_vehicles=u)
        for cls, n, u in db.execute(
            select(Detection.vehicle_class, func.count(), unique_vehicles)
            .where(*conditions)
            .group_by(Detection.vehicle_class)
            .order_by(func.count().desc(), Detection.vehicle_class)
        ).all()
    ]

    # 4. By camera
    by_camera = [
        CameraStats(camera_id=cid, camera_name=name, detections=n, unique_vehicles=u)
        for cid, name, n, u in db.execute(
            select(Camera.camera_id, Camera.camera_name, func.count(), unique_vehicles)
            .join(Camera, Camera.camera_id == Detection.camera_id)
            .where(*conditions)
            .group_by(Camera.camera_id, Camera.camera_name)
            .order_by(func.count().desc(), Camera.camera_id)
        ).all()
    ]

    # 5. Timeline: one point per hour/day, empty buckets filled with zeros
    bucket = _bucket_expression(db, interval).label("bucket")
    found = {
        _bucket_to_datetime(b): (n, u)
        for b, n, u in db.execute(
            select(bucket, func.count(), unique_vehicles)
            .where(*conditions)
            .group_by(bucket)
            .order_by(bucket)
        ).all()
    }
    timeline: List[TimelinePoint] = []
    for i in range(bucket_count):
        start_of_bucket = first_bucket + i * step
        n, u = found.get(start_of_bucket, (0, 0))
        timeline.append(TimelinePoint(bucket_start=start_of_bucket, detections=n, unique_vehicles=u))

    return HistoryAnalytics(
        start_time=start_time,
        end_time=end_time,
        interval=interval,
        camera_id=camera_id,
        vehicle_class=vehicle_class,
        totals=totals,
        by_class=by_class,
        by_camera=by_camera,
        timeline=timeline,
    )