from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.detection import DetectionPage, DetectionRead
from app.schemas.vehicle import VehicleClass
from app.services import detection_service
from app.services.detection_service import (
    DetectionNotFoundError,
    InvalidFilterError,
    VehicleNotFoundError,
)

router = APIRouter(prefix="/api/v1/detections", tags=["Detections"])


@router.get("", response_model=DetectionPage)
def list_detections(
    camera_id: Optional[str] = Query(None),
    vehicle_class: Optional[VehicleClass] = Query(None),
    number_plate: Optional[str] = Query(None, description="Exact plate; spaces and dashes are ignored"),
    global_vehicle_id: Optional[str] = Query(None),
    start_time: Optional[datetime] = Query(None, description="Must include a timezone, e.g. ...Z"),
    end_time: Optional[datetime] = Query(None, description="Must include a timezone, e.g. ...Z"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Detection history, newest first, with pagination."""
    try:
        total, rows = detection_service.search_detections(
            db,
            camera_id=camera_id,
            vehicle_class=vehicle_class.value if vehicle_class else None,
            number_plate=number_plate,
            global_vehicle_id=global_vehicle_id,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
            offset=offset,
        )
    except InvalidFilterError as error:
        raise HTTPException(status_code=422, detail=str(error))
    return DetectionPage(total=total, limit=limit, offset=offset, items=rows)


# NOTE: this route is declared before "/{detection_id}" on purpose
@router.get("/history/{vehicle_id}", response_model=DetectionPage)
def vehicle_history(
    vehicle_id: str,
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """All detections of one AI-identified vehicle (global_vehicle_id), newest first."""
    try:
        total, rows = detection_service.vehicle_history(
            db, vehicle_id, start_time, end_time, limit, offset
        )
    except VehicleNotFoundError:
        raise HTTPException(status_code=404, detail=f"No detections for vehicle '{vehicle_id}'")
    except InvalidFilterError as error:
        raise HTTPException(status_code=422, detail=str(error))
    return DetectionPage(total=total, limit=limit, offset=offset, items=rows)


@router.get("/{detection_id}", response_model=DetectionRead)
def get_detection(detection_id: int, db: Session = Depends(get_db)):
    try:
        return detection_service.get_detection(db, detection_id)
    except DetectionNotFoundError:
        raise HTTPException(status_code=404, detail=f"Detection {detection_id} not found")