from enum import Enum

from sqlalchemy import Boolean, Integer, String
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class DayType(str, Enum):
    WEEKDAY = "WEEKDAY"
    SUNDAY = "SUNDAY"


class AttendanceSession(Base):
    __tablename__ = "attendance_sessions"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    code: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    day_type: Mapped[DayType] = mapped_column(
        SQLEnum(
            DayType,
            name="attendance_day_type",
        ),
        nullable=False,
    )

    display_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    attendance_records = relationship(
    "Attendance",
    back_populates="attendance_session",
    )

    # attendance_session = relationship(
    # "AttendanceSession",
    # back_populates="attendance_records",
    # )