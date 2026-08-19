from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Attendance(Base):
    __tablename__ = "attendance"

    __table_args__ = (
        UniqueConstraint(
            "attendance_date",
            "attendance_session_id",
            name="uq_attendance_date_session",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    attendance_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    attendance_session_id: Mapped[int] = mapped_column(
        ForeignKey("attendance_sessions.id"),
        nullable=False,
    )

    writer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    # session = relationship(
    # "AttendanceSession",
    # back_populates="attendance_records",
    # )  

    attendance_session = relationship(
    "AttendanceSession",
    back_populates="attendance_records",
    )  

    writer = relationship(
        "User",
    )

    versions = relationship(
    "AttendanceVersion",
    back_populates="attendance",
    cascade="all, delete-orphan",
    )