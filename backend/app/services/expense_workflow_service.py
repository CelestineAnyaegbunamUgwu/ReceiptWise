
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import AuditEvent, Expense
from app.services.financial_validation_service import (
    FinancialValidationService,
)
from app.services.policy_evaluation_service import (
    PolicyEvaluationService,
)


class ExpenseWorkflowService:
    """
    Coordinates controlled expense workflow transitions.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def submit_expense(
        self,
        expense_id: UUID,
        actor_id: UUID,
    ) -> Expense:
        """
        Submit an employee's own draft expense for review.

        Submission requires successful financial validation
        and a compliant expense policy evaluation.
        """

        try:
            expense = self.db.get(Expense, expense_id)

            if expense is None:
                raise ValueError("Expense not found.")

            if expense.submitted_by != actor_id:
                raise PermissionError(
                    "You cannot submit another user's expense."
                )

            if expense.status != "draft":
                raise ValueError(
                    "Only draft expenses can be submitted."
                )

            # Stage 1: Validate financial consistency.
            financial_service = FinancialValidationService(
                self.db
            )

            financial_validation = (
                financial_service.validate_expense(expense.id)
            )

            if financial_validation.validation_status != "passed":
                raise ValueError(
                    "Expense cannot be submitted: financial validation "
                    f"is {financial_validation.validation_status}."
                )

            # Stage 2: Evaluate the applicable expense policy.
            policy_service = PolicyEvaluationService(self.db)

            policy_evaluation = policy_service.evaluate_expense(
                expense.id
            )

            if policy_evaluation.evaluation_result != "compliant":
                raise ValueError(
                    "Expense cannot be submitted: policy evaluation "
                    "is non_compliant."
                )

            # Stage 3: Submit only after both checks succeed.
            expense = self.db.get(Expense, expense_id)

            if expense is None:
                raise ValueError("Expense not found.")

            previous_status = expense.status
            expense.status = "submitted"

            audit_event = AuditEvent(
                actor_id=actor_id,
                entity_type="expense",
                entity_id=expense.id,
                action="expense_submitted",
                before_data={
                    "status": previous_status,
                },
                after_data={
                    "status": expense.status,
                },
            )

            self.db.add(audit_event)
            self.db.commit()
            self.db.refresh(expense)

            return expense

        except Exception:
            self.db.rollback()
            raise
