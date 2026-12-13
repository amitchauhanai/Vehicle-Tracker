from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.analytics import CurrentAnalytics, HistoryAnalytics
from app.schemas.vehicle import VehicleClass
from app.services import analytics_service
from app.services.camera_service import CameraNotFoundError
from app.services.detection_service import InvalidFilterError

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/current", response_model=CurrentAnalytics)
def current_analytics(db: Session = Depends(get_db)):
    """
    Live numbers: unique vehicles visible now, counts by class, camera health
    (active / inactive / stale) and per-camera counts.
    """
    return analytics_service.current_analytics(db)


@router.get("/history", response_model=HistoryAnalytics)
def history_analytics(
    start_time: Optional[datetime] = Query(None, description="Default: 24 hours before end_time"),
    end_time: Optional[datetime] = Query(None, description="Default: now"),
    camera_id: Optional[str] = Query(None),
    vehicle_class: Optional[VehicleClass] = Query(None),
    interval: Literal["hour", "day"] = Query("hour", description="Size of timeline buckets"),
    db: Session = Depends(get_db),
):
    """
    Aggregated history: totals, by class, by camera and a timeline.
    Times must include a timezone (use Z for UTC).
    """
    try:
        return analytics_service.history_analytics(
            db,
            start_time=start_time,
            end_time=end_time,
            camera_id=camera_id,
            vehicle_class=vehicle_class.value if vehicle_class else None,
            interval=interval,
        )
    except InvalidFilterError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except CameraNotFoundError:
        raise HTTPException(status_code=404, detail=f"Camera '{camera_id}' not found")