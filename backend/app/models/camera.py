from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, Float, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.types import UTCDateTime, utcnow


class Camera(Base):
    __tablename__ = "cameras"
    __table_args__ = (
        CheckConstraint("latitude >= -90 AND latitude <= 90", name="ck_camera_latitude"),
        CheckConstraint("longitude >= -180 AND longitude <= 180", name="ck_camera_longitude"),
    )

    camera_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    camera_name: Mapped[str] = mapped_column(String(120), nullable=False)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False
    )
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)

    detections = relationship("Detection", back_populates="camera")
    active_tracks = relationship("ActiveTrack", back_populates="camera")
    snapshots = relationship("ProcessedSnapshot", back_populates="camera")