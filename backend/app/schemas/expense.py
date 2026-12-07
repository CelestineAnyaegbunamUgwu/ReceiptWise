from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import Field

from app.schemas.base import BaseSchema


class ExpenseCreate(BaseSchema):
    """
    Schema for submitting expense information.

    The backend derives submitted_by from the authenticated user.
    The backend controls the initial status.
    """

    receipt_id: UUID

    merchant_name: str | None = Field(
        default=None,
        max_length=255
    )

    expense_date: date | None = None

    category: str = Field(
        min_length=1,
        max_length=100
    )

    description: str | None = None

    subtotal: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2
    )

    tax_amount: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2
    )

    total_amount: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2
    )

    currency: str = Field(
        default="EUR",
        min_length=3,
        max_length=3
    )


class ExpenseResponse(BaseSchema):
    """
    Public expense information returned by the API.
    """

    id: UUID
    receipt_id: UUID
    merchant_name: str | None
    expense_date: date | None
    category: str
    description: str | None
    subtotal: Decimal | None
    tax_amount: Decimal | None
    total_amount: Decimal
    currency: str
    status: str
    created_at: datetime
    updated_at: datetime