from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class AttendanceEntry(Base):
    __tablename__ = "attendance_entries"

    __table_args__ = (
    UniqueConstraint(
        "attendance_version_id",
        "attendance_group_id",
        name="uq_attendance_entry_version_group",
    ),
    CheckConstraint(
        "total >= 0 AND "
        "present >= 0 AND "
        "leave >= 0 AND "
        "sick >= 0 AND "
        "ex >= 0 AND "
        "staff >= 0",
        name="ck_attendance_non_negative",
    ),
    CheckConstraint(
        "total = present + leave + sick + ex + staff",
        name="ck_attendance_total_breakdown",
    ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    attendance_version_id: Mapped[int] = mapped_column(
        ForeignKey("attendance_versions.id"),
        nullable=False,
    )

    attendance_group_id: Mapped[int] = mapped_column(
        ForeignKey("attendance_groups.id"),
        nullable=False,
    )

    total: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    present: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    leave: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    sick: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    ex: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    staff: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    attendance_version = relationship(
        "AttendanceVersion",
        back_populates="entries",
    )

    attendance_group = relationship(
        "AttendanceGroup",
    )