from sqlalchemy import String, Boolean, func, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models import User


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    type: Mapped[str] = mapped_column(String(250), nullable=False, default="new_message")
    title: Mapped[str] = mapped_column(String(250), nullable=True)
    header: Mapped[str] = mapped_column(String(250), nullable=True)
    link: Mapped[str] = mapped_column(String(250), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    user: Mapped["User"] = relationship("User", back_populates="notifications")

    def __str__(self) -> str:
        return str(self.id)

    def __repr__(self) -> str:
        return f"Notification(id={self.id}, type='{self.type}')"
