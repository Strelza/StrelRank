"""SQLAlchemy ORM models."""
import uuid
from decimal import Decimal

from sqlalchemy import ForeignKey, JSON, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class SORItem(Base):
    __tablename__ = "sor_items"

    sor_code: Mapped[str] = mapped_column(String(100), primary_key=True)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    unit: Mapped[str] = mapped_column(String(50), nullable=False)
    unit_rate: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)


class BOQ(Base):
    __tablename__ = "boqs"

    boq_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    drawing_id: Mapped[str] = mapped_column(String(100), nullable=False)
    grand_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False, default=0)
    warnings: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    line_items: Mapped[list["BOQLineItem"]] = relationship(
        back_populates="boq", cascade="all, delete-orphan"
    )


class BOQLineItem(Base):
    __tablename__ = "boq_line_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    boq_id: Mapped[str] = mapped_column(ForeignKey("boqs.boq_id"), nullable=False)
    scope_item_id: Mapped[str] = mapped_column(String(100), nullable=False)
    sor_code: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    unit: Mapped[str] = mapped_column(String(50), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(15, 4), nullable=False)
    unit_rate: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)

    boq: Mapped["BOQ"] = relationship(back_populates="line_items")
