import logging
from datetime import datetime, timedelta
from typing import Optional, Tuple

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.active_track import ActiveTrack
from app.models.camera import Camera
from app.models.detection import Detection
from app.models.snapshot import ProcessedSnapshot
from app.models.types import utcnow
from app.schemas.vehicle import SnapshotIn
from app.services.camera_service import CameraNotFoundError

logger = logging.getLogger("vehicle_tracking.snapshots")


class CameraInactiveError(Exception):
    """The camera exists but is deactivated."""


class StaleSnapshotError(Exception):
    """The snapshot is older than one we already processed."""

    def __init__(self, latest_captured_at: datetime):
        self.latest_captured_at = latest_captured_at


class FutureSnapshotError(Exception):
    """captured_at is too far in the future (wrong clock on the AI machine)."""


def _find_snapshot(db: Session, camera_id: str, snapshot_id: str) -> Optional[ProcessedSnapshot]:
    return db.scalar(
        select(ProcessedSnapshot).where(
            ProcessedSnapshot.camera_id == camera_id,
            ProcessedSnapshot.snapshot_id == snapshot_id,
        )
    )


def process_snapshot(
    db: Session, camera_id: str, snapshot: SnapshotIn
) -> Tuple[ProcessedSnapshot, bool]:
    """
    Store one complete snapshot for a camera.
    Returns (record, is_new). is_new is False when this snapshot was already processed.
    """
    # 1. The camera must exist and be active
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise CameraNotFoundError(camera_id)
    if not camera.is_active:
        raise CameraInactiveError(camera_id)

    # 2. Idempotency: same snapshot sent again -> do nothing, answer OK
    existing = _find_snapshot(db, camera_id, snapshot.snapshot_id)
    if existing is not None:
        return existing, False

    # 3. Reject timestamps from the future (they would block all later snapshots)
    now = utcnow()
    max_skew = timedelta(seconds=get_settings().max_future_skew_seconds)
    if snapshot.captured_at > now + max_skew:
        raise FutureSnapshotError(snapshot.snapshot_id)

    # 4. Reject snapshots older than the newest one we already have
    latest = db.scalar(
        select(func.max(ProcessedSnapshot.captured_at)).where(
            ProcessedSnapshot.camera_id == camera_id
        )
    )
    if latest is not None and snapshot.captured_at < latest:
        raise StaleSnapshotError(latest)

    # 5. Save everything in ONE transaction: all of it, or none of it
    try:
        record = ProcessedSnapshot(
            camera_id=camera_id,
            snapshot_id=snapshot.snapshot_id,
            captured_at=snapshot.captured_at,
            received_at=now,
            vehicle_count=len(snapshot.vehicles),
        )
        db.add(record)

        # The snapshot REPLACES the current visible set of this camera
        db.execute(delete(ActiveTrack).where(ActiveTrack.camera_id == camera_id))

        for vehicle in snapshot.vehicles:
            fields = dict(
                camera_id=camera_id,
                snapshot_id=snapshot.snapshot_id,
                local_track_id=vehicle.local_track_id,
                global_vehicle_id=vehicle.global_vehicle_id,
                vehicle_class=vehicle.vehicle_class.value,
                number_plate=vehicle.number_plate,
                confidence=vehicle.confidence,
                observed_at=snapshot.captured_at,
            )
            db.add(Detection(**fields))    # permanent history
            db.add(ActiveTrack(**fields))  # "visible right now"

        camera.last_seen_at = now
        db.commit()
    except IntegrityError:
        # Two identical snapshots arrived at the same moment: the database blocked one.
        db.rollback()
        existing = _find_snapshot(db, camera_id, snapshot.snapshot_id)
        if existing is not None:
            return existing, False
        raise
    except Exception:
        db.rollback()
        logger.exception("Snapshot %s for camera %s failed and was rolled back",
                         snapshot.snapshot_id, camera_id)
        raise

    db.refresh(record)
    logger.info(
        "Snapshot accepted: camera=%s snapshot=%s vehicles=%d",
        camera_id, snapshot.snapshot_id, len(snapshot.vehicles),
    )
    return record, True