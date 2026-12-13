from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.current_state import CurrentVehiclesResponse
from app.services import vehicle_service
from app.services.camera_service import CameraNotFoundError

router = APIRouter(prefix="/api/v1/vehicles", tags=["Vehicles"])


@router.get("/current", response_model=CurrentVehiclesResponse)
def current_vehicles(
    camera_id: Optional[str] = Query(None, description="Only look at this camera"),
    db: Session = Depends(get_db),
):
    """
    Vehicles visible RIGHT NOW (not lifetime totals).

    - `total_vehicles`: de-duplicated by the AI's global_vehicle_id.
    - `total_camera_observations`: raw sightings, one per vehicle per camera.
    - `per_camera_counts`: visible count for each camera, with its freshness status.
    Inactive, stale and never-reported cameras are NOT counted.
    """
    try:
        return vehicle_service.compute_current_state(db, camera_id)
    except CameraNotFoundError:
        raise HTTPException(status_code=404, detail=f"Camera '{camera_id}' not found")