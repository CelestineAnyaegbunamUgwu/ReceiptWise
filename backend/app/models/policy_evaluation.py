
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class PolicyEvaluation(Base):
    __tablename__ = "policy_evaluations"

    __table_args__ = (
        CheckConstraint(
            "policy_version >= 1",
            name="policy_version_minimum_one",
        ),
        CheckConstraint(
            "expense_amount >= 0",
            name="expense_amount_non_negative",
        ),
        Index(
            "ix_policy_evaluations_expense_evaluated_at",
            "expense_id",
            "evaluated_at",
        ),
        Index(
            "ix_policy_evaluations_policy_rule_id",
            "policy_rule_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    expense_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("expenses.id", ondelete="RESTRICT"),
        nullable=False,
    )

    policy_rule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("expense_policy_rules.id", ondelete="RESTRICT"),
        nullable=False,
    )

    policy_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    expense_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    evaluation_result: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )

    evaluation_details: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )

    expense: Mapped["Expense"] = relationship(
        back_populates="policy_evaluations"
    )

    policy_rule: Mapped["ExpensePolicyRule"] = relationship(
        back_populates="policy_evaluations"
    )
