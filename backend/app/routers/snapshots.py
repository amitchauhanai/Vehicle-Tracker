import logging

from fastapi import APIRouter, BackgroundTasks, Depends, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import ApiError
from app.schemas.snapshot import SnapshotAck
from app.schemas.vehicle import SnapshotIn
from app.services import analytics_service, snapshot_service
from app.services.camera_service import CameraNotFoundError
from app.services.snapshot_service import (
    CameraInactiveError,
    FutureSnapshotError,
    StaleSnapshotError,
)
from app.utils.security import require_api_key
from app.websocket.events import count_updated_message, snapshot_updated_message
from app.websocket.manager import manager

logger = logging.getLogger("vehicle_tracking.snapshots")

router = APIRouter(prefix="/api/v1/cameras", tags=["Snapshots (AI ingestion)"])


def _schedule_live_updates(background_tasks, db, record, payload) -> None:
    """Prepare the WebSocket messages now, send them after the HTTP response."""
    if manager.connection_count == 0:
        return  # nobody is listening: skip the extra work
    try:
        analytics = analytics_service.current_analytics(db)
        vehicles = [v.model_dump(mode="json") for v in payload.vehicles]
        background_tasks.add_task(
            manager.broadcast,
            snapshot_updated_message(
                camera_id=record.camera_id,
                captured_at=record.captured_at,
                vehicles=vehicles,
                system_unique_vehicle_count=analytics.total_vehicles,
            ),
        )
        background_tasks.add_task(manager.broadcast, count_updated_message(analytics))
    except Exception:
        # The snapshot is already saved. A problem with the live feed must not fail the request.
        logger.exception("Could not prepare live updates for snapshot %s", record.snapshot_id)


@router.post(
    "/{camera_id}/snapshots",
    response_model=SnapshotAck,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_api_key)],
    responses={
        200: {"description": "Duplicate snapshot: already processed, nothing changed"},
        401: {"description": "Missing or invalid X-API-Key"},
        404: {"description": "Camera not found (code: camera_not_found)"},
        409: {"description": "Camera inactive (camera_inactive) or snapshot older than the latest (stale_snapshot)"},
        422: {"description": "Invalid payload (validation_error) or timestamp in the future (future_timestamp)"},
        503: {"description": "Database temporarily unavailable: retry later"},
    },
)
def receive_snapshot(
    camera_id: str,
    payload: SnapshotIn,
    response: Response,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """
    Receive a COMPLETE snapshot of the vehicles currently visible in one camera.
    It replaces the camera's current visible set. History is kept.
    Requires the header  X-API-Key.
    New snapshots are also pushed to the dashboards through WebSocket (/ws/live).
    """
    try:
        record, is_new = snapshot_service.process_snapshot(db, camera_id, payload)
    except CameraNotFoundError:
        raise ApiError(404, "camera_not_found", f"Camera '{camera_id}' not found")
    except CameraInactiveError:
        raise ApiError(409, "camera_inactive", f"Camera '{camera_id}' is inactive")
    except FutureSnapshotError:
        raise ApiError(
            422, "future_timestamp",
            "captured_at is too far in the future. Check the clock of the AI machine.",
        )
    except StaleSnapshotError as error:
        raise ApiError(
            409, "stale_snapshot",
            "Snapshot is older than the latest processed snapshot "
            f"({error.latest_captured_at.isoformat()}); ignored.",
        )

    if is_new:
        _schedule_live_updates(background_tasks, db, record, payload)
    else:
        response.status_code = status.HTTP_200_OK

    return SnapshotAck(
        status="accepted" if is_new else "duplicate",
        camera_id=record.camera_id,
        snapshot_id=record.snapshot_id,
        captured_at=record.captured_at,
        visible_vehicle_count=record.vehicle_count,
    )