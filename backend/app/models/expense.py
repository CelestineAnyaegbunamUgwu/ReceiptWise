
import uuid
from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    Uuid,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Expense(Base):
    __tablename__ = "expenses"

    __table_args__ = (
        UniqueConstraint(
            "receipt_id",
            name="uq_expenses_receipt_id"
        ),
        Index(
            "ix_expenses_status_created_at",
            "status",
            "created_at"
        ),
        Index(
            "ix_expenses_category",
            "category"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    receipt_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("receipts.id"),
        nullable=False
    )

    submitted_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    merchant_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    expense_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    category: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    subtotal: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2),
        nullable=True
    )

    tax_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2),
        nullable=True
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="EUR",
        server_default="EUR"
    )

    status: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="draft",
        server_default="draft"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    receipt: Mapped["Receipt"] = relationship(
        back_populates="expense"
    )

    submitter: Mapped["User"] = relationship(
        back_populates="submitted_expenses"
    )
    policy_evaluations: Mapped[list["PolicyEvaluation"]] = relationship(
        back_populates="expense"
    )
    financial_validations: Mapped[list["FinancialValidation"]] = relationship(
        back_populates="expense"
    )
    approval_decisions: Mapped[list["ApprovalDecision"]] = relationship(
        back_populates="expense"
    )
