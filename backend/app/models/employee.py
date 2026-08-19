from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String,text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_code: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    faculty_type_id: Mapped[int] = mapped_column(
        ForeignKey("faculty_types.id"),
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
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

    faculty_type = relationship(
        "FacultyType",
        back_populates="employees",
    )

    users = relationship(
        "User",
        back_populates="employee",
    )