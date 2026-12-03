from __future__ import annotations

import shutil
from sqlalchemy import Integer, String, ForeignKey, Boolean, DateTime, func, event
from sqlalchemy.orm import relationship, Mapped, mapped_column
from pathlib import Path
from app.logs.logger_config import logger

from app.database import Base
from app.utils.upload import MESSAGES_STORAGE_FOLDER

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models import Role, Notification, UserCourse, Biography


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(250), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_login: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notifications_to_email: Mapped[bool] = mapped_column(Boolean, default=True)

    biography: Mapped[Biography | None] = relationship(
        "Biography",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )

    role_id: Mapped[int] = mapped_column(Integer, ForeignKey("roles.id"), nullable=False)
    role: Mapped[Role] = relationship("Role", back_populates="users")

    sent_messages = relationship("Message", foreign_keys="Message.sender_id", back_populates="sender", passive_deletes=True)
    received_messages = relationship("Message", foreign_keys="Message.recipient_id", back_populates="recipient", passive_deletes=True)

    notifications: Mapped[list[Notification]] = relationship("Notification", back_populates="user", cascade="all, delete-orphan",)

    user_courses: Mapped[list[UserCourse]] = relationship(
        "UserCourse",
        back_populates="user",
    )

    def __str__(self) -> str:
        return f"{self.email}"

    def __repr__(self) -> str:
        return f"User(id={self.id}, email={self.email})"


@event.listens_for(User, "before_delete")
def delete_user_message_files(mapper, connection, target):
    """Безопасное удаление файлов сообщений пользователя"""

    base_storage_path = Path(MESSAGES_STORAGE_FOLDER)
    folder_path = base_storage_path / str(target.id)

    if not folder_path.exists():
        return

    try:
        shutil.rmtree(folder_path)
    except Exception as e:
        logger.error(f"❌Ошибка при удалении папки {folder_path}: {e}")
