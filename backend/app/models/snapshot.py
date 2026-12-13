from datetime import datetime

from sqlalchemy import ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.types import UTCDateTime, utcnow


class ProcessedSnapshot(Base):
    __tablename__ = "processed_snapshots"
    __table_args__ = (
        UniqueConstraint("camera_id", "snapshot_id", name="uq_snapshot_per_camera"),
        Index("ix_snapshot_camera_captured", "camera_id", "captured_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    camera_id: Mapped[str] = mapped_column(ForeignKey("cameras.camera_id"), nullable=False)
    snapshot_id: Mapped[str] = mapped_column(String(128), nullable=False)
    captured_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    vehicle_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    camera = relationship("Camera", back_populates="snapshots")