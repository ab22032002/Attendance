# from datetime import datetime

# from sqlalchemy import Boolean, DateTime, String
# from sqlalchemy.orm import Mapped, mapped_column, relationship

# from app.db.base import Base


# class Student(Base):
#     __tablename__ = "students"

#     id: Mapped[int] = mapped_column(primary_key=True)
#     student_code: Mapped[str] = mapped_column(
#         String(50),
#         unique=True,
#         nullable=False,
#     )
#     name: Mapped[str] = mapped_column(
#         String(150),
#         nullable=False,
#     )
#     is_active: Mapped[bool] = mapped_column(
#         Boolean,
#         nullable=False,
#         default=True,
#     )
#     created_at: Mapped[datetime] = mapped_column(
#         DateTime,
#         nullable=False,
#     )
#     updated_at: Mapped[datetime] = mapped_column(
#         DateTime,
#         nullable=False,
#     )

#     users = relationship(
#         "User",
#         back_populates="student",
#     )

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True)

    student_code: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(150),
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

    users = relationship(
        "User",
        back_populates="student",
    )