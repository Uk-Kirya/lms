from sqlalchemy import Integer, String, Boolean, Text, event, ForeignKey, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from typing import List
from slugify import slugify

from app.database import Base

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models import Category, Message


class Video(Base):
    __tablename__ = 'videos'

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(250), unique=True, nullable=False, index=True)
    cover: Mapped[str] = mapped_column(String, nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=True)
    video: Mapped[str] = mapped_column(String, nullable=True)
    duration: Mapped[int] = mapped_column(Integer, nullable=True)
    file: Mapped[str] = mapped_column(String, nullable=True)
    order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    slug: Mapped[str] = mapped_column(String(250), unique=True, nullable=False)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    category_id: Mapped[int] = mapped_column(Integer, ForeignKey("categories.id"), nullable=False)
    category: Mapped["Category"] = relationship("Category", back_populates="videos")

    messages: Mapped[List["Message"]] = relationship("Message", back_populates="video")

    def __str__(self) -> str:
        return self.title

    def __repr__(self) -> str:
        return f"Video(id={self.id}, title='{self.title}')"


@event.listens_for(Video, "before_insert")
def slug__generate(mapper, connection, target):
    if not target.slug and target.title:
        target.slug = slugify(target.title)


@event.listens_for(Video, 'before_update')
def update_slug(mapper, connection, target):
    if target.slug and (not target.slug or target.slug != slugify(target.title)):
        target.slug = slugify(target.title)
