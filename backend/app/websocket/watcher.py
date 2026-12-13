"""
Background task that notices camera status changes
(fresh -> stale when a camera goes silent, deactivation, new camera, ...).
Nothing else triggers these changes, so we check regularly.
"""
import asyncio
import logging
from typing import Any, Callable, Dict, List, Optional, Tuple

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.services.analytics_service import current_analytics
from app.services.vehicle_service import compute_current_state
from app.websocket.events import camera_status_message, count_updated_message
from app.websocket.manager import manager

logger = logging.getLogger("vehicle_tracking.watcher")

StatusMap = Dict[str, Dict[str, Any]]


def detect_status_changes(
    db: Session, previous: Optional[StatusMap]
) -> Tuple[StatusMap, List[Dict[str, Any]]]:
    """
    Compare the cameras' status now with the status at the last check.
    Returns (status_now, messages_to_send). The first call (previous=None) sends nothing.
    """
    state = compute_current_state(db)
    current: StatusMap = {
        row.camera_id: {
            "camera_name": row.camera_name,
            "status": row.status,
            "last_seen_at": row.last_seen_at,
        }
        for row in state.per_camera_counts
    }
    if previous is None:
        return current, []

    messages: List[Dict[str, Any]] = []
    for camera_id, info in current.items():
        old = previous.get(camera_id)
        if old is None or old["status"] != info["status"]:
            messages.append(
                camera_status_message(
                    camera_id=camera_id,
                    camera_name=info["camera_name"],
                    status=info["status"],
                    previous_status=old["status"] if old else None,
                    last_seen_at=info["last_seen_at"],
                    as_of=state.as_of,
                )
            )
    if messages:
        # a status change usually changes the live counts too
        messages.append(count_updated_message(current_analytics(db)))
    return current, messages


def _check_once(session_factory: Callable[[], Session], previous: Optional[StatusMap]):
    with session_factory() as db:
        return detect_status_changes(db, previous)


async def watch_camera_status(app, interval_seconds: float) -> None:
    previous: Optional[StatusMap] = None
    logger.info("Camera status watcher started (every %s s)", interval_seconds)
    while True:
        try:
            previous, messages = await run_in_threadpool(
                _check_once, app.state.session_factory, previous
            )
            for message in messages:
                await manager.broadcast(message)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Camera status check failed; will try again")
        await asyncio.sleep(interval_seconds)