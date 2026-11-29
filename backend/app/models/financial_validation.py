
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class FinancialValidation(Base):
    __tablename__ = "financial_validations"

    __table_args__ = (
        CheckConstraint(
            "subtotal_calculated >= 0",
            name="subtotal_calculated_non_negative",
        ),
        CheckConstraint(
            "tax_calculated >= 0",
            name="tax_calculated_non_negative",
        ),
        CheckConstraint(
            "expected_total >= 0",
            name="expected_total_non_negative",
        ),
        CheckConstraint(
            "extracted_total >= 0",
            name="extracted_total_non_negative",
        ),
        Index(
            "ix_financial_validations_expense_validated_at",
            "expense_id",
            "validated_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    expense_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("expenses.id", ondelete="RESTRICT"),
        nullable=False,
    )

    subtotal_calculated: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    tax_calculated: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    expected_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    extracted_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    discrepancy: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    validation_status: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )

    validation_details: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    validated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    expense: Mapped["Expense"] = relationship(
        back_populates="financial_validations"
    )
