from sqlalchemy import String, Text, event
from sqlalchemy.orm import Mapped, mapped_column
from slugify import slugify
from app.database import Base


class Page(Base):
    __tablename__ = "pages"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(250), unique=True, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=True)
    type: Mapped[str] = mapped_column(String(250), nullable=False, default="text_page")
    slug: Mapped[str] = mapped_column(String(250), unique=True, nullable=False)

    def __str__(self) -> str:
        return self.title

    def __repr__(self) -> str:
        return f"Page(id={self.id}, title='{self.title}')"


@event.listens_for(Page, "before_insert")
def slug__generate(mapper, connection, target):
    if not target.slug and target.title:
        target.slug = slugify(target.title)


@event.listens_for(Page, 'before_update')
def update_slug(mapper, connection, target):
    if target.slug and (not target.slug or target.slug != slugify(target.title)):
        target.slug = slugify(target.title)
