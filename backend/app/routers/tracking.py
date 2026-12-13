from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.tracking import GlobalTrackingResponse
from app.services import tracking_service
from app.services.detection_service import VehicleNotFoundError

router = APIRouter(prefix="/api/v1/tracking", tags=["Tracking"])


@router.get("/global/{vehicle_id}", response_model=GlobalTrackingResponse)
def track_global_vehicle(
    vehicle_id: str,
    limit: int = Query(500, ge=1, le=2000, description="Max observations (the newest are kept)"),
    db: Session = Depends(get_db),
):
    """
    Where was this vehicle seen? Chronological camera observations for one global_vehicle_id.

    The coordinates are CAMERA locations, not vehicle GPS positions. This is a
    camera-to-camera observation history, not an exact route.
    """
    try:
        return tracking_service.get_global_tracking(db, vehicle_id, limit)
    except VehicleNotFoundError:
        raise HTTPException(status_code=404, detail=f"No observations for vehicle '{vehicle_id}'")