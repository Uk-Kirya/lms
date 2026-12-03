from __future__ import annotations

from datetime import datetime, date
from sqlalchemy import ForeignKey, DateTime, UniqueConstraint, func, Date
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models import User, Course


class UserCourse(Base):
    __tablename__ = "user_courses"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
    )

    purchased_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    expires_at: Mapped[date | None] = mapped_column(Date, nullable=True)

    user: Mapped[User] = relationship(
        "User",
        back_populates="user_courses",
    )

    course: Mapped[Course] = relationship(
        "Course",
        back_populates="user_courses",
    )

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "course_id",
            name="uq_user_course",
        ),
    )
