from datetime import datetime
from typing import Optional

from sqlalchemy import Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.types import UTCDateTime, utcnow


class Detection(Base):
    __tablename__ = "detections"
    __table_args__ = (
        Index("ix_detection_camera_observed", "camera_id", "observed_at"),
        Index("ix_detection_global_observed", "global_vehicle_id", "observed_at"),
    )

    detection_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    snapshot_id: Mapped[str] = mapped_column(String(128), nullable=False)
    camera_id: Mapped[str] = mapped_column(ForeignKey("cameras.camera_id"), nullable=False)
    local_track_id: Mapped[str] = mapped_column(String(128), nullable=False)
    global_vehicle_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    vehicle_class: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    number_plate: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)

    camera = relationship("Camera", back_populates="detections")