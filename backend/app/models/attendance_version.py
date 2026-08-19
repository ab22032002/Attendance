from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class AttendanceVersion(Base):
    __tablename__ = "attendance_versions"

    __table_args__ = (
        UniqueConstraint(
            "attendance_id",
            "version_number",
            name="uq_attendance_version_number",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    attendance_id: Mapped[int] = mapped_column(
        ForeignKey("attendance.id"),
        nullable=False,
    )

    version_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    written_by: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )

    written_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    previous_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("attendance_versions.id"),
        nullable=True,
    )

    content_hash: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
    )

    attendance = relationship(
        "Attendance",
        back_populates="versions",
    )

    writer = relationship(
        "User",
    )

    previous_version = relationship(
        "AttendanceVersion",
        remote_side=[id],
    )

    entries = relationship(
    "AttendanceEntry",
    back_populates="attendance_version",
    cascade="all, delete-orphan",
    )

    approval_stages = relationship(
    "AttendanceApprovalStage",
    back_populates="attendance_version",
    cascade="all, delete-orphan",
    )