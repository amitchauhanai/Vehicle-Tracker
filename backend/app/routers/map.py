from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.geojson import CameraFeatureCollection, ObservationFeatureCollection
from app.schemas.vehicle import VehicleClass
from app.services import map_service
from app.services.camera_service import CameraNotFoundError

router = APIRouter(prefix="/api/v1/map", tags=["Map (GeoJSON)"])


@router.get("/cameras", response_model=CameraFeatureCollection)
def map_cameras(
    is_active: Optional[bool] = Query(None, description="Only active / only inactive cameras"),
    db: Session = Depends(get_db),
):
    """
    All cameras as a GeoJSON FeatureCollection of Points.
    Coordinates are [longitude, latitude]. RTSP URLs are never included.
    """
    return map_service.camera_feature_collection(db, is_active)


@router.get("/observations", response_model=ObservationFeatureCollection)
def map_observations(
    camera_id: Optional[str] = Query(None),
    vehicle_class: Optional[VehicleClass] = Query(None),
    db: Session = Depends(get_db),
):
    """
    Vehicles visible RIGHT NOW, as GeoJSON Points (one feature per vehicle sighting).

    IMPORTANT: each point is the location of the CAMERA that sees the vehicle.
    It is NOT the vehicle's GPS position.
    Inactive and stale cameras are not included.
    """
    try:
        return map_service.observation_feature_collection(
            db, camera_id, vehicle_class.value if vehicle_class else None
        )
    except CameraNotFoundError:
        raise HTTPException(status_code=404, detail=f"Camera '{camera_id}' not found")