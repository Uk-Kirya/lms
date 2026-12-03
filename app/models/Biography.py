from __future__ import annotations

import shutil
from sqlalchemy import String, ForeignKey, event, Date
from sqlalchemy.orm import relationship, Mapped, mapped_column
from pathlib import Path
from app.logs.logger_config import logger
from datetime import date

from app.database import Base
from app import settings
from app.utils.upload import MESSAGES_STORAGE_FOLDER

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models import User


class Biography(Base):
    __tablename__ = "biographies"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    user: Mapped[User] = relationship("User", back_populates="biography")

    name: Mapped[str] = mapped_column(String(250), nullable=True)
    surname: Mapped[str] = mapped_column(String(250), nullable=True)
    patronymic: Mapped[str] = mapped_column(String(250), nullable=True)
    photo: Mapped[str] = mapped_column(String, nullable=True)
    female: Mapped[str] = mapped_column(String(250), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)

    phone: Mapped[str] = mapped_column(String(250), nullable=True)

    country: Mapped[str] = mapped_column(String(250), nullable=True)
    city: Mapped[str] = mapped_column(String(250), nullable=True)
    district: Mapped[str] = mapped_column(String(250), nullable=True)
    house: Mapped[str] = mapped_column(String(250), nullable=True)
    apartment: Mapped[str] = mapped_column(String(250), nullable=True)

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"Biography(id={self.id}, title='{self.name}')"


@event.listens_for(Biography, "before_delete")
def delete_user_files(mapper, connection, target):
    """Безопасное удаление аватарки пользователя и пустой папки"""
    if not target.photo:
        return

    upload_dir = getattr(settings, 'UPLOAD_DIR', 'uploads')
    file_path = Path(upload_dir) / target.photo

    # Дополнительная проверка безопасности: файл должен быть внутри UPLOAD_DIR
    try:
        resolved_path = file_path.resolve()
        upload_path = Path(upload_dir).resolve()

        if upload_path in resolved_path.parents and resolved_path.exists():
            resolved_path.unlink()  # удаляем файл

            # Пытаемся удалить родительскую папку
            parent_dir = resolved_path.parent
            # Проверяем, что папка пустая и это не корневая папка uploads
            if parent_dir != upload_path and parent_dir.exists():
                try:
                    parent_dir.rmdir()  # удаляет только пустую папку
                except OSError:
                    # Папка не пустая или другая ошибка - просто игнорируем
                    pass
    except (OSError, ValueError) as e:
        logger.error(e)


@event.listens_for(Biography, "before_delete")
def delete_user_message_files(mapper, connection, target):
    """Безопасное удаление файлов сообщений пользователя"""

    base_storage_path = Path(MESSAGES_STORAGE_FOLDER)
    folder_path = base_storage_path / str(target.id)

    if not folder_path.exists():
        return

    try:
        shutil.rmtree(folder_path)
    except Exception as e:
        logger.error(f"❌Ошибка при удалении папка {folder_path}: {e}")