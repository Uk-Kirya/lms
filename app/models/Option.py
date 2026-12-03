from sqlalchemy import String, Text, event
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class Option(Base):
    __tablename__ = "options"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(250), unique=True, nullable=False)
    variable: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=True)
    image: Mapped[str] = mapped_column(String, nullable=True)

    def __str__(self) -> str:
        return self.title

    def __repr__(self) -> str:
        return f"Option(id={self.id}, title='{self.title}')"
