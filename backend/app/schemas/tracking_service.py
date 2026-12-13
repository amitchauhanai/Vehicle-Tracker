from typing import List

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.camera import Camera
from app.models.detection import Detection
from app.schemas.tracking import CameraVisit, GlobalTrackingResponse, TrackingObservation
from app.services.detection_service import VehicleNotFoundError


def get_global_tracking(db: Session, vehicle_id: str, limit: int) -> GlobalTrackingResponse:
    """Camera-to-camera observation history of one AI-identified vehicle."""
    same_vehicle = Detection.global_vehicle_id == vehicle_id

    total = db.scalar(select(func.count()).select_from(Detection).where(same_vehicle)) or 0
    if total == 0:
        raise VehicleNotFoundError(vehicle_id)

    # Class and plate come from the most confident detections (over ALL history)
    vehicle_class = db.scalar(
        select(Detection.vehicle_class)
        .where(same_vehicle)
        .order_by(Detection.confidence.desc(), Detection.observed_at.desc())
        .limit(1)
    )
    number_plate = db.scalar(
        select(Detection.number_plate)
        .where(same_vehicle, Detection.number_plate.is_not(None))
        .order_by(Detection.confidence.desc(), Detection.observed_at.desc())
        .limit(1)
    )

    # Take the NEWEST `limit` observations, then show them oldest -> newest
    rows = db.execute(
        select(Detection, Camera)
        .join(Camera, Camera.camera_id == Detection.camera_id)
        .where(same_vehicle)
        .order_by(Detection.observed_at.desc(), Detection.detection_id.desc())
        .limit(limit)
    ).all()
    rows.reverse()

    observations: List[TrackingObservation] = []
    visits: List[CameraVisit] = []
    for detection, camera in rows:
        observations.append(
            TrackingObservation(
                camera_id=camera.camera_id,
                camera_name=camera.camera_name,
                camera_latitude=camera.latitude,
                camera_longitude=camera.longitude,
                observed_at=detection.observed_at,
                local_track_id=detection.local_track_id,
            )
        )
        if visits and visits[-1].camera_id == camera.camera_id:
            visits[-1].last_seen_at = detection.observed_at
            visits[-1].observation_count += 1
        else:
            visits.append(
                CameraVisit(
                    camera_id=camera.camera_id,
                    camera_name=camera.camera_name,
                    camera_latitude=camera.latitude,
                    camera_longitude=camera.longitude,
                    first_seen_at=detection.observed_at,
                    last_seen_at=detection.observed_at,
                    observation_count=1,
                )
            )

    return GlobalTrackingResponse(
        global_vehicle_id=vehicle_id,
        vehicle_class=vehicle_class,
        number_plate=number_plate,
        total_observations=total,
        truncated=total > len(observations),
        camera_sequence=visits,
        observations=observations,
    )