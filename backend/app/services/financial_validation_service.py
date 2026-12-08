
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import Expense, FinancialValidation


class FinancialValidationService:
    """
    Performs and records independent financial validation
    for an expense.
    """

    PASSED = "passed"
    FAILED = "failed"
    INCOMPLETE = "incomplete"

    def __init__(self, db: Session) -> None:
        self.db = db

    def validate_expense(
        self,
        expense_id: UUID,
    ) -> FinancialValidation:
        """
        Compare the calculated expense total with the
        total recorded from the receipt.

        Missing subtotal or tax produces an incomplete
        validation rather than assuming either value is zero.
        """

        try:
            expense = self.db.get(Expense, expense_id)

            if expense is None:
                raise ValueError("Expense not found.")

            validated_at = datetime.now(timezone.utc)

            subtotal = expense.subtotal
            tax_amount = expense.tax_amount
            extracted_total = Decimal(str(expense.total_amount))

            if subtotal is None or tax_amount is None:
                subtotal_calculated = (
                    Decimal(str(subtotal))
                    if subtotal is not None
                    else Decimal("0.00")
                )

                tax_calculated = (
                    Decimal(str(tax_amount))
                    if tax_amount is not None
                    else Decimal("0.00")
                )

                expected_total = subtotal_calculated + tax_calculated

                discrepancy = (
                    extracted_total - expected_total
                )

                validation_status = self.INCOMPLETE

                missing_fields = []

                if subtotal is None:
                    missing_fields.append("subtotal")

                if tax_amount is None:
                    missing_fields.append("tax_amount")

                validation_details = {
                    "reason": "Required financial information is missing.",
                    "missing_fields": missing_fields,
                    "currency": expense.currency,
                    "validated_at": validated_at.isoformat(),
                }

            else:
                subtotal_calculated = Decimal(str(subtotal))
                tax_calculated = Decimal(str(tax_amount))

                expected_total = (
                    subtotal_calculated + tax_calculated
                )

                discrepancy = (
                    extracted_total - expected_total
                )

                validation_status = (
                    self.PASSED
                    if discrepancy == Decimal("0.00")
                    else self.FAILED
                )

                validation_details = {
                    "currency": expense.currency,
                    "calculation": (
                        "subtotal + tax_amount = expected_total"
                    ),
                    "subtotal": str(subtotal_calculated),
                    "tax_amount": str(tax_calculated),
                    "expected_total": str(expected_total),
                    "extracted_total": str(extracted_total),
                    "discrepancy": str(discrepancy),
                    "validated_at": validated_at.isoformat(),
                }

            validation = FinancialValidation(
                expense_id=expense.id,
                subtotal_calculated=subtotal_calculated,
                tax_calculated=tax_calculated,
                expected_total=expected_total,
                extracted_total=extracted_total,
                discrepancy=discrepancy,
                validation_status=validation_status,
                validation_details=validation_details,
            )

            self.db.add(validation)
            self.db.commit()
            self.db.refresh(validation)

            return validation

        except Exception:
            self.db.rollback()
            raise
