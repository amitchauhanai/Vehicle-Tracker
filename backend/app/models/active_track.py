from datetime import datetime
from typing import Optional

from sqlalchemy import Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.types import UTCDateTime, utcnow


class ActiveTrack(Base):
    __tablename__ = "active_tracks"
    __table_args__ = (
        UniqueConstraint("camera_id", "local_track_id", name="uq_active_track_per_camera"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    camera_id: Mapped[str] = mapped_column(
        ForeignKey("cameras.camera_id"), nullable=False, index=True
    )
    snapshot_id: Mapped[str] = mapped_column(String(128), nullable=False)
    local_track_id: Mapped[str] = mapped_column(String(128), nullable=False)
    global_vehicle_id: Mapped[Optional[str]] = mapped_column(
        String(128), nullable=True, index=True
    )
    vehicle_class: Mapped[str] = mapped_column(String(32), nullable=False)
    number_plate: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False
    )

    camera = relationship("Camera", back_populates="active_tracks")