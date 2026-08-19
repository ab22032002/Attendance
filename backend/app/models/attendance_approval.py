from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.approval import ApprovalStage, ApprovalStatus


class AttendanceApprovalStage(Base):
    __tablename__ = "attendance_approval_stages"

    __table_args__ = (
        UniqueConstraint(
            "attendance_version_id",
            "stage",
            name="uq_approval_stage_version_stage",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    attendance_version_id: Mapped[int] = mapped_column(
        ForeignKey("attendance_versions.id"),
        nullable=False,
    )

    stage: Mapped[ApprovalStage] = mapped_column(
        SQLEnum(
            ApprovalStage,
            name="approval_stage",
        ),
        nullable=False,
    )

    status: Mapped[ApprovalStatus] = mapped_column(
        SQLEnum(
            ApprovalStatus,
            name="approval_status",
        ),
        nullable=False,
    )

    assigned_to: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    deadline_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    attendance_version = relationship(
        "AttendanceVersion",
        back_populates="approval_stages",
    )

    assigned_user = relationship(
        "User",
    )