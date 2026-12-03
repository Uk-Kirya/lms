from pathlib import Path
from typing import List

from sqlalchemy import Integer, String, Boolean, Text, event, DateTime, func, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from slugify import slugify
from app.logs.logger_config import logger

from app import settings
from app.database import Base

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models import Course, Video


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(250), unique=True, nullable=False, index=True)
    cover: Mapped[str] = mapped_column(String, nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    slug: Mapped[str] = mapped_column(String(250), unique=True, nullable=False)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    videos: Mapped[List["Video"]] = relationship("Video", back_populates="category", order_by="Video.order")

    course_id: Mapped[int] = mapped_column(Integer, ForeignKey("courses.id"), nullable=False)
    course: Mapped["Course"] = relationship("Course", back_populates="categories")

    def __str__(self) -> str:
        return self.title

    def __repr__(self) -> str:
        return f"Category(id={self.id}, title='{self.title}')"


@event.listens_for(Category, "before_insert")
def slug__generate(mapper, connection, target):
    if not target.slug and target.title:
        target.slug = slugify(target.title)


@event.listens_for(Category, 'before_update')
def update_slug(mapper, connection, target):
    if target.slug and (not target.slug or target.slug != slugify(target.title)):
        target.slug = slugify(target.title)


@event.listens_for(Category, "before_delete")
def delete_cover_file(mapper, connection, target):
    """Безопасное удаление файла обложки и пустой папки"""
    if not target.cover:
        return

    upload_dir = getattr(settings, 'UPLOAD_DIR', 'uploads')
    file_path = Path(upload_dir) / target.cover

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
