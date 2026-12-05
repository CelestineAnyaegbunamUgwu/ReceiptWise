from uuid import UUID

from sqlalchemy import select

from app.models import Expense
from app.repositories.base import BaseRepository


class ExpenseRepository(BaseRepository[Expense]):
    """
    Repository providing database operations specific to expenses.
    """

    def __init__(self, db):
        super().__init__(db, Expense)

    def get_by_receipt_id(self, receipt_id: UUID) -> Expense | None:
        """
        Retrieve an expense associated with a receipt.
        """

        statement = select(Expense).where(
            Expense.receipt_id == receipt_id
        )

        return self.db.scalars(statement).first()

    def get_by_submitter(
        self,
        submitted_by: UUID,
        limit: int = 100,
        offset: int = 0
    ) -> list[Expense]:
        """
        Retrieve expenses submitted by a specific user.
        """

        if limit <= 0:
            raise ValueError("Limit must be greater than zero.")

        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        statement = (
            select(Expense)
            .where(Expense.submitted_by == submitted_by)
            .order_by(Expense.created_at.desc())
            .limit(limit)
            .offset(offset)
        )

        return list(self.db.scalars(statement).all())

    def get_by_status(
        self,
        status: str,
        limit: int = 100,
        offset: int = 0
    ) -> list[Expense]:
        """
        Retrieve expenses filtered by workflow status.
        """

        if limit <= 0:
            raise ValueError("Limit must be greater than zero.")

        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        statement = (
            select(Expense)
            .where(Expense.status == status)
            .order_by(Expense.created_at.desc())
            .limit(limit)
            .offset(offset)
        )

        return list(self.db.scalars(statement).all())