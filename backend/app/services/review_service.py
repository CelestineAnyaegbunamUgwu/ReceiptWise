
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditEvent, Expense, Role, UserRole


class ReviewService:
    """
    Handles authorized review of submitted expenses.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def review_expense(
        self,
        expense_id: UUID,
        actor_id: UUID,
        comments: str | None = None,
    ) -> Expense:
        """
        Move a submitted expense into the under_review state.
        """

        try:
            assigned_roles = set(
                self.db.scalars(
                    select(Role.name)
                    .join(UserRole, UserRole.role_id == Role.id)
                    .where(UserRole.user_id == actor_id)
                ).all()
            )

            if not assigned_roles.intersection(
                {"Reviewer", "Administrator"}
            ):
                raise PermissionError(
                    "You do not have permission to review expenses."
                )

            expense_statement = (
                select(Expense)
                .where(Expense.id == expense_id)
                .with_for_update()
            )

            expense = self.db.scalars(
                expense_statement
            ).first()

            if expense is None:
                raise ValueError("Expense not found.")

            if expense.submitted_by == actor_id:
                raise PermissionError(
                    "You cannot review your own expense."
                )

            if expense.status != "submitted":
                raise ValueError(
                    "Only submitted expenses can be reviewed."
                )

            if comments is not None:
                comments = comments.strip() or None

            previous_status = expense.status
            expense.status = "under_review"

            audit_event = AuditEvent(
                actor_id=actor_id,
                entity_type="expense",
                entity_id=expense.id,
                action="expense_reviewed",
                before_data={
                    "status": previous_status,
                },
                after_data={
                    "status": expense.status,
                    "comments": comments,
                },
            )

            self.db.add(audit_event)
            self.db.commit()
            self.db.refresh(expense)

            return expense

        except Exception:
            self.db.rollback()
            raise
