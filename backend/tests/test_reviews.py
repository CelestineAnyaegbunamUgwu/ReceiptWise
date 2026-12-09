
from uuid import uuid4

from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models import (
    ApprovalDecision,
    AuditEvent,
    Expense,
    PolicyEvaluation,
    Receipt,
    Role,
    User,
    UserRole,
)
from app.services import PolicyEvaluationService


def test_reviewer_can_review_submitted_expense():
    employee_email = f"review-employee-{uuid4().hex}@example.com"
    reviewer_email = f"review-user-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    storage_key = None
    employee_id = None
    reviewer_id = None
    receipt_id = None
    expense_id = None

    try:
        # Register the employee.
        registration = client.post(
            "/auth/register",
            json={
                "email": employee_email,
                "full_name": "Review Test Employee",
                "password": password,
            },
        )
        assert registration.status_code == 201
        employee_id = registration.json()["id"]

        # Register the reviewer.
        registration = client.post(
            "/auth/register",
            json={
                "email": reviewer_email,
                "full_name": "Review Test Reviewer",
                "password": password,
            },
        )
        assert registration.status_code == 201
        reviewer_id = registration.json()["id"]

        # Assign the Reviewer role.
        db = SessionLocal()
        try:
            reviewer_role = (
                db.query(Role)
                .filter(Role.name == "Reviewer")
                .one()
            )

            db.add(
                UserRole(
                    user_id=reviewer_id,
                    role_id=reviewer_role.id,
                )
            )
            db.commit()
        finally:
            db.close()

        # Authenticate the employee.
        login = client.post(
            "/auth/login",
            json={
                "email": employee_email,
                "password": password,
            },
        )
        assert login.status_code == 200

        employee_headers = {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }

        # Upload a receipt.
        upload = client.post(
            "/receipts/upload",
            headers=employee_headers,
            files={
                "file": (
                    "review-test-receipt.pdf",
                    b"%PDF-1.7\nReceiptWise review test\n%%EOF",
                    "application/pdf",
                )
            },
        )
        assert upload.status_code == 201

        receipt_data = upload.json()
        receipt_id = receipt_data["id"]

        # Create an expense.
        expense_response = client.post(
            "/expenses",
            headers=employee_headers,
            json={
                "receipt_id": receipt_id,
                "merchant_name": "Review Test Store",
                "category": "Office supplies",
                "subtotal": "45.00",
                "tax_amount": "5.00",
                "total_amount": "50.00",
                "currency": "EUR",
            },
        )
        assert expense_response.status_code == 201

        expense_id = expense_response.json()["id"]

        # Place the expense in the submitted state.
        # Submission validation is tested separately.
        db = SessionLocal()
        try:
            expense = db.get(Expense, expense_id)
            assert expense is not None

            expense.status = "submitted"
            db.commit()
            # Give the employee the Approver role to test self-approval protection.
            approver_role = (
                db.query(Role)
                .filter(Role.name == "Approver")
                .one()
            )

            db.add(
                UserRole(
                    user_id=employee_id,
                    role_id=approver_role.id,
                )
            )
            db.commit()
            receipt = db.get(Receipt, receipt_id)
            storage_key = receipt.storage_key
        finally:
            db.close()
        # Employees must not approve their own expenses,
        # even if they have the Approver role.
        self_approval_response = client.post(
            f"/approvals/expenses/{expense_id}/decision",
            headers=employee_headers,
            json={
                "decision": "approved",
                "comments": "Testing self-approval prevention.",
            },
        )

        assert self_approval_response.status_code == 403
        # Authenticate the reviewer.
        login = client.post(
            "/auth/login",
            json={
                "email": reviewer_email,
                "password": password,
            },
        )
        assert login.status_code == 200

        reviewer_headers = {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }

        # Verify the expense appears in the review queue.
        queue_response = client.get(
            "/reviews/queue",
            headers=reviewer_headers,
        )
        assert queue_response.status_code == 200
        assert any(
            item["id"] == expense_id
            for item in queue_response.json()
        )

        # Review the expense.
        review_response = client.post(
            f"/reviews/expenses/{expense_id}",
            headers=reviewer_headers,
            json={
                "comments": "Receipt and expense details reviewed."
            },
        )

        assert review_response.status_code == 200

        assert review_response.status_code == 200
        assert review_response.json()["status"] == "under_review"

        # A reviewed expense must not be reviewed again.
        duplicate_review_response = client.post(
            f"/reviews/expenses/{expense_id}",
            headers=reviewer_headers,
            json={
                "comments": "Attempting a duplicate review."
            },
        )
        assert duplicate_review_response.status_code == 400

        # A Reviewer must not be allowed to make approval decisions.
        approval_response = client.post(
            f"/approvals/expenses/{expense_id}/decision",
            headers=reviewer_headers,
            json={
                "decision": "approved",
                "comments": "Reviewer must not approve expenses.",
            },
        )
        assert approval_response.status_code == 403

        # Grant the Approver role.
        db = SessionLocal()
        try:
            approver_role = (
                db.query(Role)
                .filter(Role.name == "Approver")
                .one()
            )

            db.add(
                UserRole(
                    user_id=reviewer_id,
                    role_id=approver_role.id,
                )
            )
            db.commit()

            # Run the actual policy evaluation service.
            evaluation = PolicyEvaluationService(
                db
            ).evaluate_expense(expense_id)

            assert evaluation.evaluation_result == "compliant"
        finally:
            db.close()

        # Approve the reviewed expense.
        successful_approval = client.post(
            f"/approvals/expenses/{expense_id}/decision",
            headers=reviewer_headers,
            json={
                "decision": "approved",
                "comments": "Expense approved after policy verification.",
            },
        )

        assert successful_approval.status_code == 201
        assert successful_approval.json()["decision"] == "approved"
        # An already-approved expense cannot receive another decision.
        duplicate_approval = client.post(
            f"/approvals/expenses/{expense_id}/decision",
            headers=reviewer_headers,
            json={
                "decision": "rejected",
                "comments": "Attempting a duplicate decision.",
            },
        )

        assert duplicate_approval.status_code == 400
        # Verify the audit event.
        db = SessionLocal()
        try:
            expense = db.get(Expense, expense_id)
            assert expense.status == "approved"

            audit_event = (
                db.query(AuditEvent)
                .filter(
                    AuditEvent.entity_id == expense.id,
                    AuditEvent.action == "expense_reviewed",
                )
                .one()
            )
            approval_decision = (
                db.query(ApprovalDecision)
                .filter(
                    ApprovalDecision.expense_id == expense.id
                )
                .one()
            )

            assert approval_decision.decision == "approved"
            assert str(approval_decision.decided_by) == reviewer_id
            assert (
                approval_decision.comments
                == "Expense approved after policy verification."
            )
            assert str(audit_event.actor_id) == reviewer_id
            assert audit_event.before_data["status"] == "submitted"
            assert audit_event.after_data["status"] == "under_review"
            assert (
                audit_event.after_data["comments"]
                == "Receipt and expense details reviewed."
            )
        finally:
            db.close()
        # Unauthenticated users must not access the review queue.
        unauthenticated_queue_response = client.get(
            "/reviews/queue"
        )

        assert unauthenticated_queue_response.status_code == 401
    finally:
        # Clean up database records.
        db = SessionLocal()
        try:
            if expense_id:
                db.query(AuditEvent).filter(
                    AuditEvent.entity_id == expense_id
                ).delete(synchronize_session=False)
                db.query(ApprovalDecision).filter(
                    ApprovalDecision.expense_id == expense_id
                ).delete(synchronize_session=False)

                db.query(PolicyEvaluation).filter(
                    PolicyEvaluation.expense_id == expense_id
                ).delete(synchronize_session=False)
                expense = db.get(Expense, expense_id)
                if expense is not None:
                    db.delete(expense)

            if receipt_id:
                receipt = db.get(Receipt, receipt_id)
                if receipt is not None:
                    storage_key = receipt.storage_key
                    db.delete(receipt)

            if reviewer_id:
                db.query(UserRole).filter(
                    UserRole.user_id == reviewer_id
                ).delete(synchronize_session=False)

            if employee_id:
                employee = db.get(User, employee_id)
                if employee is not None:
                    db.delete(employee)

            if reviewer_id:
                reviewer = db.get(User, reviewer_id)
                if reviewer is not None:
                    db.delete(reviewer)

            db.commit()
        finally:
            db.close()

        if storage_key:
            stored_file = settings.UPLOAD_DIRECTORY / storage_key
            stored_file.unlink(missing_ok=True)

def test_approver_can_reject_reviewed_expense():
    employee_email = f"reject-employee-{uuid4().hex}@example.com"
    approver_email = f"reject-approver-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    storage_key = None
    employee_id = None
    approver_id = None
    receipt_id = None
    expense_id = None

    try:
        # Register employee.
        registration = client.post(
            "/auth/register",
            json={
                "email": employee_email,
                "full_name": "Rejection Test Employee",
                "password": password,
            },
        )
        assert registration.status_code == 201
        employee_id = registration.json()["id"]

        # Register approver.
        registration = client.post(
            "/auth/register",
            json={
                "email": approver_email,
                "full_name": "Rejection Test Approver",
                "password": password,
            },
        )
        assert registration.status_code == 201
        approver_id = registration.json()["id"]

        # Assign Approver role.
        db = SessionLocal()
        try:
            approver_role = (
                db.query(Role)
                .filter(Role.name == "Approver")
                .one()
            )

            db.add(
                UserRole(
                    user_id=approver_id,
                    role_id=approver_role.id,
                )
            )
            db.commit()
        finally:
            db.close()

        # Authenticate employee.
        login = client.post(
            "/auth/login",
            json={
                "email": employee_email,
                "password": password,
            },
        )
        assert login.status_code == 200

        employee_headers = {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }

        # Upload receipt.
        upload = client.post(
            "/receipts/upload",
            headers=employee_headers,
            files={
                "file": (
                    "rejection-test-receipt.pdf",
                    b"%PDF-1.7\nReceiptWise rejection test\n%%EOF",
                    "application/pdf",
                )
            },
        )
        assert upload.status_code == 201
        receipt_id = upload.json()["id"]

        # Create expense.
        expense_response = client.post(
            "/expenses",
            headers=employee_headers,
            json={
                "receipt_id": receipt_id,
                "merchant_name": "Rejection Test Store",
                "category": "Office supplies",
                "subtotal": "40.00",
                "tax_amount": "5.00",
                "total_amount": "45.00",
                "currency": "EUR",
            },
        )
        assert expense_response.status_code == 201
        expense_id = expense_response.json()["id"]

        # Move expense to under_review for isolated workflow testing.
        db = SessionLocal()
        try:
            expense = db.get(Expense, expense_id)
            expense.status = "under_review"
            db.commit()

            receipt = db.get(Receipt, receipt_id)
            storage_key = receipt.storage_key

            # Generate actual compliant policy evaluation.
            evaluation = PolicyEvaluationService(
                db
            ).evaluate_expense(expense.id)

            assert evaluation.evaluation_result == "compliant"
        finally:
            db.close()

        # Authenticate approver.
        login = client.post(
            "/auth/login",
            json={
                "email": approver_email,
                "password": password,
            },
        )
        assert login.status_code == 200

        approver_headers = {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }

        # Reject expense.
        rejection = client.post(
            f"/approvals/expenses/{expense_id}/decision",
            headers=approver_headers,
            json={
                "decision": "rejected",
                "comments": "Supporting documentation requires correction.",
            },
        )

        assert rejection.status_code == 201
        assert rejection.json()["decision"] == "rejected"

        # Verify persisted rejection and audit event.
        db = SessionLocal()
        try:
            expense = db.get(Expense, expense_id)
            assert expense.status == "rejected"

            decision = (
                db.query(ApprovalDecision)
                .filter(
                    ApprovalDecision.expense_id == expense.id
                )
                .one()
            )

            assert decision.decision == "rejected"
            assert str(decision.decided_by) == approver_id
            assert (
                decision.comments
                == "Supporting documentation requires correction."
            )

            audit_event = (
                db.query(AuditEvent)
                .filter(
                    AuditEvent.entity_id == expense.id,
                    AuditEvent.action == "expense_rejected",
                )
                .one()
            )

            assert audit_event.before_data["status"] == "under_review"
            assert audit_event.after_data["status"] == "rejected"
        finally:
            db.close()

    finally:
        # Clean up database records.
        db = SessionLocal()
        try:
            if expense_id:
                db.query(AuditEvent).filter(
                    AuditEvent.entity_id == expense_id
                ).delete(synchronize_session=False)

                db.query(ApprovalDecision).filter(
                    ApprovalDecision.expense_id == expense_id
                ).delete(synchronize_session=False)

                db.query(PolicyEvaluation).filter(
                    PolicyEvaluation.expense_id == expense_id
                ).delete(synchronize_session=False)

                expense = db.get(Expense, expense_id)
                if expense is not None:
                    db.delete(expense)

            if receipt_id:
                receipt = db.get(Receipt, receipt_id)
                if receipt is not None:
                    storage_key = receipt.storage_key
                    db.delete(receipt)

            if approver_id:
                db.query(UserRole).filter(
                    UserRole.user_id == approver_id
                ).delete(synchronize_session=False)

            if employee_id:
                employee = db.get(User, employee_id)
                if employee is not None:
                    db.delete(employee)

            if approver_id:
                approver = db.get(User, approver_id)
                if approver is not None:
                    db.delete(approver)

            db.commit()
        finally:
            db.close()

        if storage_key:
            stored_file = settings.UPLOAD_DIRECTORY / storage_key
            stored_file.unlink(missing_ok=True)

client = TestClient(app)
