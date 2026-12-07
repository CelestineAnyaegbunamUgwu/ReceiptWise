from datetime import date
from decimal import Decimal, InvalidOperation
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Expense
from app.repositories import ExpenseRepository, ReceiptRepository


class ExpenseService:
    """
    Handles expense creation, retrieval and workflow status management.
    """

    ALLOWED_CURRENCIES = {"EUR", "USD", "GBP", "NGN"}

    ALLOWED_STATUSES = {
        "draft",
        "submitted",
        "under_review",
        "approved",
        "rejected",
        "paid",
    }

    def __init__(self, db: Session) -> None:
        self.db = db
        self.expense_repository = ExpenseRepository(db)
        self.receipt_repository = ReceiptRepository(db)

    def create_expense(
        self,
        receipt_id: UUID,
        submitted_by: UUID,
        category: str,
        total_amount: Decimal,
        currency: str = "EUR",
        merchant_name: str | None = None,
        description: str | None = None,
        expense_date: date | None = None,
        subtotal: Decimal | None = None,
        tax_amount: Decimal | None = None,
    ) -> Expense:
        """
        Create a draft expense linked to an existing receipt.
        """

        category = category.strip()
        currency = currency.strip().upper()

        if not category:
            raise ValueError("Expense category is required.")

        if currency not in self.ALLOWED_CURRENCIES:
            raise ValueError("Unsupported expense currency.")

        try:
            total_amount = Decimal(str(total_amount))

            if subtotal is not None:
                subtotal = Decimal(str(subtotal))

            if tax_amount is not None:
                tax_amount = Decimal(str(tax_amount))

        except (InvalidOperation, ValueError):
            raise ValueError("Invalid monetary amount.")

        amounts = [
            amount
            for amount in (total_amount, subtotal, tax_amount)
            if amount is not None
        ]

        if any(not amount.is_finite() for amount in amounts):
            raise ValueError("Monetary amounts must be finite.")

        if total_amount <= 0:
            raise ValueError("Total amount must be greater than zero.")

        if subtotal is not None and subtotal < 0:
            raise ValueError("Subtotal cannot be negative.")

        if tax_amount is not None and tax_amount < 0:
            raise ValueError("Tax amount cannot be negative.")

        if (
            subtotal is not None
            and tax_amount is not None
            and subtotal + tax_amount != total_amount
        ):
            raise ValueError(
                "Subtotal plus tax must equal the total amount."
            )

        if merchant_name is not None:
            merchant_name = merchant_name.strip() or None

        if description is not None:
            description = description.strip() or None

        receipt = self.receipt_repository.get_by_id(receipt_id)

        if receipt is None:
            raise ValueError("Receipt does not exist.")

        if receipt.uploaded_by != submitted_by:
            raise ValueError(
                "The receipt does not belong to this user."
            )

        if receipt.duplicate_of_receipt_id is not None:
            raise ValueError(
                "An expense cannot be created from a duplicate receipt."
            )

        if self.expense_repository.get_by_receipt_id(receipt_id):
            raise ValueError(
                "An expense already exists for this receipt."
            )

        expense = Expense(
            receipt_id=receipt_id,
            submitted_by=submitted_by,
            merchant_name=merchant_name,
            expense_date=expense_date,
            category=category,
            description=description,
            subtotal=subtotal,
            tax_amount=tax_amount,
            total_amount=total_amount,
            currency=currency,
            status="draft",
        )

        try:
            self.expense_repository.create(expense)
            self.db.commit()
            self.db.refresh(expense)
            return expense

        except IntegrityError:
            self.db.rollback()
            raise ValueError(
                "An expense already exists for this receipt."
            )

        except Exception:
            self.db.rollback()
            raise

    def get_expense(self, expense_id: UUID) -> Expense | None:
        """Retrieve an expense by its ID."""

        return self.expense_repository.get_by_id(expense_id)

    def get_by_receipt_id(
        self,
        receipt_id: UUID
    ) -> Expense | None:
        """Retrieve an expense using its receipt ID."""

        return self.expense_repository.get_by_receipt_id(receipt_id)

    def get_by_submitter(
        self,
        submitted_by: UUID,
        limit: int = 100,
        offset: int = 0
    ) -> list[Expense]:
        """Retrieve expenses belonging to a specific user."""

        return self.expense_repository.get_by_submitter(
            submitted_by,
            limit,
            offset
        )

    def get_by_status(
        self,
        status: str,
        limit: int = 100,
        offset: int = 0
    ) -> list[Expense]:
        """Retrieve expenses filtered by status."""

        return self.expense_repository.get_by_status(
            status,
            limit,
            offset
        )