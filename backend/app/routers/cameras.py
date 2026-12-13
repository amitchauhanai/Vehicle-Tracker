from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.camera import CameraCreate, CameraRead, CameraUpdate
from app.services import camera_service
from app.services.camera_service import CameraAlreadyExistsError, CameraNotFoundError
from app.utils.security import require_api_key

router = APIRouter(prefix="/api/v1/cameras", tags=["Cameras"])


def _not_found(camera_id: str) -> HTTPException:
    return HTTPException(status_code=404, detail=f"Camera '{camera_id}' not found")


@router.post(
    "",
    response_model=CameraRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_api_key)],
)
def register_camera(payload: CameraCreate, db: Session = Depends(get_db)):
    """Register a new CCTV/IP camera. Requires the X-API-Key header."""
    try:
        return camera_service.create_camera(db, payload)
    except CameraAlreadyExistsError:
        raise HTTPException(
            status_code=409, detail=f"Camera '{payload.camera_id}' already exists"
        )


@router.get("", response_model=List[CameraRead])
def get_all_cameras(
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """List registered cameras (RTSP URLs are never included)."""
    return camera_service.list_cameras(db, is_active, limit, offset)


@router.get("/{camera_id}", response_model=CameraRead)
def get_camera(camera_id: str, db: Session = Depends(get_db)):
    try:
        return camera_service.get_camera(db, camera_id)
    except CameraNotFoundError:
        raise _not_found(camera_id)


@router.patch(
    "/{camera_id}",
    response_model=CameraRead,
    dependencies=[Depends(require_api_key)],
)
def update_camera(camera_id: str, payload: CameraUpdate, db: Session = Depends(get_db)):
    """Update name, source URL, coordinates or active status. Requires X-API-Key."""
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="No fields provided to update")
    if any(value is None for value in changes.values()):
        raise HTTPException(status_code=422, detail="Fields cannot be set to null")
    try:
        return camera_service.update_camera(db, camera_id, changes)
    except CameraNotFoundError:
        raise _not_found(camera_id)


@router.delete(
    "/{camera_id}",
    response_model=CameraRead,
    dependencies=[Depends(require_api_key)],
)
def deactivate_camera(camera_id: str, db: Session = Depends(get_db)):
    """Soft delete: the camera is deactivated, its history is kept. Requires X-API-Key."""
    try:
        return camera_service.deactivate_camera(db, camera_id)
    except CameraNotFoundError:
        raise _not_found(camera_id)