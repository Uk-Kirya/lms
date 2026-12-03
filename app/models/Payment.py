from sqlalchemy import String, Integer, func, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(500), index=True, nullable=False)

    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    method: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(100), index=True, nullable=False)

    price: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(50), nullable=False)

    product: Mapped[str] = mapped_column(String(500), nullable=False)

    receipt_url: Mapped[str] = mapped_column(String(500), nullable=True)
    receipt_file: Mapped[str] = mapped_column(String(500), nullable=True)
    external_id: Mapped[str | None] = mapped_column(String(100), index=True, nullable=True)
    uuid_payment: Mapped[str | None] = mapped_column(String(100), index=True, unique=True, nullable=True)

    def __repr__(self) -> str:
        return f"Payment(id={self.id}, email='{self.email}')"
