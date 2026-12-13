from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.active_track import ActiveTrack
from app.models.camera import Camera
from app.models.types import utcnow
from app.schemas.current_state import CameraCount, CurrentVehicle, CurrentVehiclesResponse
from app.services.camera_service import CameraNotFoundError


def camera_status(camera: Camera, now: datetime, timeout_seconds: int) -> str:
    """Decide if a camera's data may be counted as 'current'."""
    if not camera.is_active:
        return "inactive"
    if camera.last_seen_at is None:
        return "no_data"
    if now - camera.last_seen_at > timedelta(seconds=timeout_seconds):
        return "stale"
    return "fresh"


def compute_current_state(
    db: Session,
    camera_id: Optional[str] = None,
    now: Optional[datetime] = None,
) -> CurrentVehiclesResponse:
    settings = get_settings()
    now = now or utcnow()
    timeout = settings.snapshot_freshness_seconds

    # 1. Which cameras are we looking at?
    query = select(Camera).order_by(Camera.camera_id)
    if camera_id is not None:
        query = query.where(Camera.camera_id == camera_id)
    cameras = list(db.scalars(query).all())
    if camera_id is not None and not cameras:
        raise CameraNotFoundError(camera_id)

    # 2. Only fresh + active cameras may contribute to live counts
    status_by_camera: Dict[str, str] = {
        c.camera_id: camera_status(c, now, timeout) for c in cameras
    }
    fresh_ids = [cid for cid, status in status_by_camera.items() if status == "fresh"]

    # 3. Load the vehicles currently visible in those cameras
    tracks: List[ActiveTrack] = []
    if fresh_ids:
        tracks = list(
            db.scalars(
                select(ActiveTrack)
                .where(ActiveTrack.camera_id.in_(fresh_ids))
                .order_by(ActiveTrack.camera_id, ActiveTrack.local_track_id)
            ).all()
        )

    # 4. Per-camera counts (raw, not de-duplicated)
    counts = Counter(track.camera_id for track in tracks)
    per_camera = [
        CameraCount(
            camera_id=c.camera_id,
            camera_name=c.camera_name,
            status=status_by_camera[c.camera_id],
            visible_count=counts.get(c.camera_id, 0),
            last_seen_at=c.last_seen_at,
        )
        for c in cameras
    ]

    # 5. De-duplicate ONLY by the AI-provided global_vehicle_id
    vehicles: List[CurrentVehicle] = []
    by_global_id: Dict[str, List[ActiveTrack]] = defaultdict(list)

    for track in tracks:
        if track.global_vehicle_id is None:
            # not identified across cameras: stays a separate camera-local vehicle
            vehicles.append(
                CurrentVehicle(
                    global_vehicle_id=None,
                    local_track_id=track.local_track_id,
                    vehicle_class=track.vehicle_class,
                    number_plate=track.number_plate,
                    observed_cameras=[track.camera_id],
                    last_seen_at=track.observed_at,
                )
            )
        else:
            by_global_id[track.global_vehicle_id].append(track)

    for global_id, group in by_global_id.items():
        most_confident = max(group, key=lambda t: t.confidence)
        with_plate = [t for t in group if t.number_plate]
        plate_source = max(with_plate, key=lambda t: t.confidence) if with_plate else None
        vehicles.append(
            CurrentVehicle(
                global_vehicle_id=global_id,
                local_track_id=None,
                vehicle_class=most_confident.vehicle_class,
                number_plate=plate_source.number_plate if plate_source else None,
                observed_cameras=sorted({t.camera_id for t in group}),
                last_seen_at=max(t.observed_at for t in group),
            )
        )

    vehicles.sort(
        key=lambda v: (-v.last_seen_at.timestamp(), v.global_vehicle_id or "", v.local_track_id or "")
    )

    return CurrentVehiclesResponse(
        as_of=now,
        freshness_timeout_seconds=timeout,
        total_vehicles=len(vehicles),
        total_camera_observations=len(tracks),
        per_camera_counts=per_camera,
        vehicles=vehicles,
    )