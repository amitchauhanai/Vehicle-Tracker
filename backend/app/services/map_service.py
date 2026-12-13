from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.active_track import ActiveTrack
from app.models.camera import Camera
from app.models.types import utcnow
from app.schemas.geojson import (
    CameraFeature,
    CameraFeatureCollection,
    CameraProperties,
    ObservationFeature,
    ObservationFeatureCollection,
    ObservationProperties,
    PointGeometry,
)
from app.services.camera_service import CameraNotFoundError
from app.services.vehicle_service import camera_status, compute_current_state


def _point(camera: Camera) -> PointGeometry:
    # GeoJSON order is [longitude, latitude]
    return PointGeometry(coordinates=[camera.longitude, camera.latitude])


def camera_feature_collection(db: Session, is_active: Optional[bool] = None) -> CameraFeatureCollection:
    # Reuse the Phase 5 logic so status and counts always match /vehicles/current
    state = compute_current_state(db)
    info = {row.camera_id: row for row in state.per_camera_counts}

    query = select(Camera).order_by(Camera.camera_id)
    if is_active is not None:
        query = query.where(Camera.is_active == is_active)

    features: List[CameraFeature] = []
    for camera in db.scalars(query).all():
        row = info[camera.camera_id]
        features.append(
            CameraFeature(
                id=camera.camera_id,
                geometry=_point(camera),
                properties=CameraProperties(
                    camera_id=camera.camera_id,
                    camera_name=camera.camera_name,
                    is_active=camera.is_active,
                    status=row.status,
                    visible_count=row.visible_count,
                    last_seen_at=camera.last_seen_at,
                ),
            )
        )
    return CameraFeatureCollection(features=features)


def observation_feature_collection(
    db: Session,
    camera_id: Optional[str] = None,
    vehicle_class: Optional[str] = None,
    now: Optional[datetime] = None,
) -> ObservationFeatureCollection:
    """Current vehicle observations, drawn at the location of the camera that sees them."""
    now = now or utcnow()
    timeout = get_settings().snapshot_freshness_seconds

    query = select(Camera).order_by(Camera.camera_id)
    if camera_id is not None:
        query = query.where(Camera.camera_id == camera_id)
    cameras = list(db.scalars(query).all())
    if camera_id is not None and not cameras:
        raise CameraNotFoundError(camera_id)

    # Same rule as everywhere else: only active cameras with fresh data count
    fresh: Dict[str, Camera] = {
        c.camera_id: c for c in cameras if camera_status(c, now, timeout) == "fresh"
    }

    features: List[ObservationFeature] = []
    if fresh:
        track_query = (
            select(ActiveTrack)
            .where(ActiveTrack.camera_id.in_(list(fresh)))
            .order_by(ActiveTrack.camera_id, ActiveTrack.local_track_id)
        )
        if vehicle_class:
            track_query = track_query.where(ActiveTrack.vehicle_class == vehicle_class)

        for track in db.scalars(track_query).all():
            camera = fresh[track.camera_id]
            features.append(
                ObservationFeature(
                    id=f"{track.camera_id}:{track.local_track_id}",
                    geometry=_point(camera),
                    properties=ObservationProperties(
                        camera_id=camera.camera_id,
                        camera_name=camera.camera_name,
                        camera_latitude=camera.latitude,
                        camera_longitude=camera.longitude,
                        vehicle_class=track.vehicle_class,
                        global_vehicle_id=track.global_vehicle_id,
                        local_track_id=track.local_track_id,
                        number_plate=track.number_plate,
                        confidence=track.confidence,
                        observed_at=track.observed_at,
                    ),
                )
            )

    return ObservationFeatureCollection(
        as_of=now,
        freshness_timeout_seconds=timeout,
        total_observations=len(features),
        features=features,
    )