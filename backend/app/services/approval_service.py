
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ApprovalDecision,
    AuditEvent,
    Expense,
    ExpensePolicyRule,
    PolicyEvaluation,
    Role,
    UserRole,
)


class ApprovalService:
    """
    Handles authorized approval and rejection of expenses.
    """

    APPROVE = "approved"
    REJECT = "rejected"

    def __init__(self, db: Session) -> None:
        self.db = db

    def decide_expense(
        self,
        expense_id: UUID,
        actor_id: UUID,
        decision: str,
        comments: str | None = None,
    ) -> ApprovalDecision:
        """
        Approve or reject a submitted expense.

        The assigned policy approver role is required.
        Administrators may also make decisions.
        """

        try:
            if decision not in {self.APPROVE, self.REJECT}:
                raise ValueError(
                    "Decision must be 'approved' or 'rejected'."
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
                    "You cannot approve or reject your own expense."
                )

            if expense.status != "under_review":
               raise ValueError(
                    "Only reviewed expenses can receive an approval decision."
                )

            assigned_roles = set(
                self.db.scalars(
                    select(Role.name)
                    .join(UserRole, UserRole.role_id == Role.id)
                    .where(UserRole.user_id == actor_id)
                ).all()
            )

            if "Administrator" not in assigned_roles:
                if "Approver" not in assigned_roles:
                    raise PermissionError(
                        "You do not have permission to approve expenses."
                    )

            latest_evaluation = self.db.scalars(
                select(PolicyEvaluation)
                .where(
                    PolicyEvaluation.expense_id == expense.id
                )
                .order_by(
                    PolicyEvaluation.evaluated_at.desc(),
                    PolicyEvaluation.id.desc(),
                )
                .limit(1)
            ).first()

            if (
                latest_evaluation is None
                or latest_evaluation.evaluation_result != "compliant"
            ):
                raise ValueError(
                    "Expense does not have a compliant policy evaluation."
                )

            policy_rule = self.db.get(
                ExpensePolicyRule,
                latest_evaluation.policy_rule_id,
            )

            if policy_rule is None:
                raise ValueError(
                    "The expense policy associated with the evaluation "
                    "could not be found."
                )

            required_role = self.db.get(
                Role,
                policy_rule.approver_role_id,
            )

            if required_role is None:
                raise ValueError(
                    "The policy's required approver role could not be found."
                )

            if (
                "Administrator" not in assigned_roles
                and required_role.name not in assigned_roles
            ):
                raise PermissionError(
                    "You do not have the role required by this expense policy."
                )

            previous_status = expense.status
            expense.status = decision

            approval_decision = ApprovalDecision(
                expense_id=expense.id,
                decided_by=actor_id,
                decision=decision,
                comments=comments,
            )

            audit_event = AuditEvent(
                actor_id=actor_id,
                entity_type="expense",
                entity_id=expense.id,
                action=f"expense_{decision}",
                before_data={
                    "status": previous_status,
                },
                after_data={
                    "status": expense.status,
                    "decision": decision,
                    "comments": comments,
                },
            )

            self.db.add(approval_decision)
            self.db.add(audit_event)

            self.db.commit()
            self.db.refresh(approval_decision)

            return approval_decision

        except Exception:
            self.db.rollback()
            raise
