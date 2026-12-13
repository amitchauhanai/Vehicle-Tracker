import logging
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.camera import Camera
from app.schemas.camera import CameraCreate

logger = logging.getLogger("vehicle_tracking.cameras")


class CameraAlreadyExistsError(Exception):
    """Raised when a camera_id is already registered."""


class CameraNotFoundError(Exception):
    """Raised when a camera_id does not exist."""


def create_camera(db: Session, data: CameraCreate) -> Camera:
    if db.get(Camera, data.camera_id) is not None:
        raise CameraAlreadyExistsError(data.camera_id)

    camera = Camera(**data.model_dump())
    db.add(camera)
    try:
        db.commit()
    except IntegrityError:
        # Two requests registered the same ID at the same moment
        db.rollback()
        raise CameraAlreadyExistsError(data.camera_id)
    db.refresh(camera)
    logger.info("Camera registered: %s", camera.camera_id)  # never log source_url
    return camera


def get_camera(db: Session, camera_id: str) -> Camera:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise CameraNotFoundError(camera_id)
    return camera


def list_cameras(
    db: Session, is_active: Optional[bool], limit: int, offset: int
) -> List[Camera]:
    query = select(Camera).order_by(Camera.camera_id)
    if is_active is not None:
        query = query.where(Camera.is_active == is_active)
    return list(db.scalars(query.offset(offset).limit(limit)).all())


def update_camera(db: Session, camera_id: str, changes: dict) -> Camera:
    camera = get_camera(db, camera_id)
    for field, value in changes.items():
        setattr(camera, field, value)
    db.commit()
    db.refresh(camera)
    logger.info("Camera updated: %s (fields: %s)", camera_id, ", ".join(changes))
    return camera


def deactivate_camera(db: Session, camera_id: str) -> Camera:
    """Soft delete: keep the row (and its history), just switch it off."""
    camera = get_camera(db, camera_id)
    if camera.is_active:
        camera.is_active = False
        db.commit()
        db.refresh(camera)
        logger.info("Camera deactivated: %s", camera_id)
    return camera