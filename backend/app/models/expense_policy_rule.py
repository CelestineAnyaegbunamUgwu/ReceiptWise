
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class ExpensePolicyRule(Base):
    __tablename__ = "expense_policy_rules"

    __table_args__ = (
        CheckConstraint(
            "max_amount >= 0",
            name="max_amount_non_negative",
        ),
        CheckConstraint(
            "version >= 1",
            name="version_minimum_one",
        ),
        CheckConstraint(
            "effective_until IS NULL OR effective_until > effective_from",
            name="valid_effective_period",
        ),
        Index(
            "ix_expense_policy_rules_category_active",
            "category",
            "is_active",
        ),
    )

    id: Mapped[str] = mapped_column(
        # Use the same UUID type convention as your other models.
        # This placeholder is replaced below by the UUID definition.
        primary_key=True
    )
