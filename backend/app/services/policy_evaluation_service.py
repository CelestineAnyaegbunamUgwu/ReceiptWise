
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    Expense,
    ExpensePolicyRule,
    PolicyEvaluation,
    Receipt,
)


class PolicyEvaluationService:
    """
    Evaluates expenses against applicable expense policy rules.

    Policy evaluation is independent of financial validation
    and approval decisions.
    """

    COMPLIANT = "compliant"
    NON_COMPLIANT = "non_compliant"

    def __init__(self, db: Session) -> None:
        self.db = db

    def evaluate_expense(
        self,
        expense_id: UUID,
    ) -> PolicyEvaluation:
        """
        Evaluate an expense against its applicable active policy.

        Records the policy version, evaluation result and details.
        """

        try:
            expense = self.db.get(Expense, expense_id)

            if expense is None:
                raise ValueError("Expense not found.")

            evaluated_at = datetime.now(timezone.utc)

            statement = (
                select(ExpensePolicyRule)
                .where(
                    ExpensePolicyRule.category == expense.category,
                    ExpensePolicyRule.currency == expense.currency,
                    ExpensePolicyRule.is_active.is_(True),
                    ExpensePolicyRule.effective_from <= evaluated_at,
                    or_(
                        ExpensePolicyRule.effective_until.is_(None),
                        ExpensePolicyRule.effective_until > evaluated_at,
                    ),
                )
                .order_by(
                    ExpensePolicyRule.version.desc(),
                    ExpensePolicyRule.effective_from.desc(),
                )
            )

            matching_rules = list(
                self.db.scalars(statement).all()
            )

            if not matching_rules:
                raise ValueError(
                    "No applicable active expense policy was found."
                )

            policy_rule = matching_rules[0]

            if (
                len(matching_rules) > 1
                and matching_rules[0].version == matching_rules[1].version
                and matching_rules[0].effective_from
                == matching_rules[1].effective_from
            ):
                raise ValueError(
                    "Multiple equally applicable expense policies found."
                )

            receipt = self.db.get(Receipt, expense.receipt_id)

            evidence_checks = {
                "receipt_linked": receipt is not None,
                "receipt_owned_by_submitter": False,
                "not_duplicate": False,
                "status_uploaded": False,
                "file_exists": False,
                "file_not_empty": False,
            }

            if receipt is not None:
                evidence_checks["receipt_owned_by_submitter"] = (
                    receipt.uploaded_by == expense.submitted_by
                )

                evidence_checks["not_duplicate"] = (
                    receipt.duplicate_of_receipt_id is None
                )

                evidence_checks["status_uploaded"] = (
                    receipt.status == "uploaded"
                )

                storage_directory = (
                    Path(settings.UPLOAD_DIRECTORY).resolve()
                )

                stored_file = (
                    storage_directory / receipt.storage_key
                ).resolve()

                # Ensure the file remains inside the receipt
                # storage directory.
                safe_storage_path = (
                    stored_file.parent == storage_directory
                )

                if safe_storage_path:
                    evidence_checks["file_exists"] = (
                        stored_file.is_file()
                    )

                    evidence_checks["file_not_empty"] = (
                        evidence_checks["file_exists"]
                        and stored_file.stat().st_size > 0
                    )

            evidence_available = all(
                evidence_checks.values()
            )

            reasons = []

            if expense.total_amount > policy_rule.max_amount:
                reasons.append(
                    "Expense exceeds the maximum permitted amount."
                )

            if (
                policy_rule.evidence_required
                and not evidence_available
            ):
                reasons.append(
                    "Required supporting receipt evidence is unavailable."
                )

            evaluation_result = (
                self.NON_COMPLIANT
                if reasons
                else self.COMPLIANT
            )

            evaluation_details = {
                "category": expense.category,
                "expense_amount": str(expense.total_amount),
                "currency": expense.currency,
                "maximum_permitted_amount": str(
                    policy_rule.max_amount
                ),
                "policy_version": policy_rule.version,
                "approver_role_id": str(
                    policy_rule.approver_role_id
                ),
                "evidence_required": policy_rule.evidence_required,
                "evidence_available": evidence_available,
                "evidence_checks": evidence_checks,
                "reasons": reasons,
                "evaluated_at": evaluated_at.isoformat(),
            }

            evaluation = PolicyEvaluation(
                expense_id=expense.id,
                policy_rule_id=policy_rule.id,
                policy_version=policy_rule.version,
                expense_amount=Decimal(
                    str(expense.total_amount)
                ),
                currency=expense.currency,
                evaluation_result=evaluation_result,
                evaluation_details=evaluation_details,
            )

            self.db.add(evaluation)
            self.db.commit()
            self.db.refresh(evaluation)

            return evaluation

        except Exception:
            self.db.rollback()
            raise
