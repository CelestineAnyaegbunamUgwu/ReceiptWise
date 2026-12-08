from decimal import Decimal
from uuid import UUID, uuid4
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models import (
    AuditEvent,
    Expense,
    FinancialValidation,
    PolicyEvaluation,
    Receipt,
    User,
)
from app.services import (
    FinancialValidationService,
    PolicyEvaluationService,
)


client = TestClient(app)


def test_authenticated_user_can_create_expense():
    email = f"expense-test-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    storage_key = None
    user_id = None
    receipt_id = None
    expense_id = None

    try:
        # Register a test user.
        registration = client.post(
            "/auth/register",
            json={
                "email": email,
                "full_name": "ReceiptWise Expense Test User",
                "password": password,
            },
        )

        assert registration.status_code == 201
        user_id = registration.json()["id"]

        # Authenticate the test user.
        login = client.post(
            "/auth/login",
            json={
                "email": email,
                "password": password,
            },
        )

        assert login.status_code == 200
        token = login.json()["access_token"]

        headers = {
            "Authorization": f"Bearer {token}"
        }

        # Upload a test receipt.
        pdf_content = (
            b"%PDF-1.7\n"
            b"ReceiptWise expense test receipt\n"
            b"%%EOF"
        )

        upload = client.post(
            "/receipts/upload",
            headers=headers,
            files={
                "file": (
                    "expense-test-receipt.pdf",
                    pdf_content,
                    "application/pdf",
                )
            },
        )

        assert upload.status_code == 201

        receipt_data = upload.json()
        receipt_id = receipt_data["id"]

        # Create an expense linked to the uploaded receipt.
        expense_response = client.post(
            "/expenses",
            headers=headers,
            json={
                "receipt_id": receipt_id,
                "merchant_name": "ReceiptWise Test Store",
                "category": "Office supplies",
                "description": "Test office supplies purchase",
                "subtotal": "45.00",
                "tax_amount": "5.00",
                "total_amount": "50.00",
                "currency": "EUR",
            },
        )

        assert expense_response.status_code == 201

        expense_data = expense_response.json()
        expense_id = expense_data["id"]

        # Verify the API response.
        assert expense_data["receipt_id"] == receipt_id
        assert expense_data["merchant_name"] == "ReceiptWise Test Store"
        assert expense_data["category"] == "Office supplies"
        assert expense_data["subtotal"] == "45.00"
        assert expense_data["tax_amount"] == "5.00"
        assert expense_data["total_amount"] == "50.00"
        assert expense_data["currency"] == "EUR"
        assert expense_data["status"] == "draft"

        assert "submitted_by" not in expense_data

        # Verify database persistence and ownership.
        db = SessionLocal()

        try:
            expense = db.get(Expense, expense_id)

            assert expense is not None
            assert str(expense.submitted_by) == user_id
            assert str(expense.receipt_id) == receipt_id
            assert expense.status == "draft"

            receipt = db.get(Receipt, receipt_id)

            assert receipt is not None
            assert str(receipt.uploaded_by) == user_id

            storage_key = receipt.storage_key

        finally:
            db.close()

    finally:
        # Remove database records in foreign-key-safe order.
        db = SessionLocal()

        try:
            if expense_id:
                expense = db.get(Expense, expense_id)
                if expense is not None:
                    db.delete(expense)
                    db.commit()

            if receipt_id:
                receipt = db.get(Receipt, receipt_id)
                if receipt is not None:
                    storage_key = receipt.storage_key
                    db.delete(receipt)
                    db.commit()

            if user_id:
                user = db.get(User, user_id)
                if user is not None:
                    db.delete(user)
                    db.commit()

        finally:
            db.close()

        # Remove the physical receipt file.
        if storage_key:
            stored_file = settings.UPLOAD_DIRECTORY / storage_key
            stored_file.unlink(missing_ok=True)


def test_expense_retrieval_enforces_ownership():
    email = f"expense-owner-{uuid4().hex}@example.com"
    other_email = f"expense-other-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    user_id = None
    other_user_id = None
    receipt_id = None
    expense_id = None
    storage_key = None

    try:
        # Register the expense owner.
        registration = client.post(
            "/auth/register",
            json={
                "email": email,
                "full_name": "Expense Owner Test",
                "password": password,
            },
        )

        assert registration.status_code == 201
        user_id = registration.json()["id"]

        # Log in as the expense owner.
        login = client.post(
            "/auth/login",
            json={
                "email": email,
                "password": password,
            },
        )

        assert login.status_code == 200

        owner_headers = {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }

        # Upload a receipt.
        upload = client.post(
            "/receipts/upload",
            headers=owner_headers,
            files={
                "file": (
                    "retrieval-test.pdf",
                    b"%PDF-1.7\nReceiptWise retrieval test\n%%EOF",
                    "application/pdf",
                )
            },
        )

        assert upload.status_code == 201
        receipt_id = upload.json()["id"]

        # Create an expense.
        creation = client.post(
            "/expenses",
            headers=owner_headers,
            json={
                "receipt_id": receipt_id,
                "merchant_name": "Retrieval Test Store",
                "category": "Office supplies",
                "subtotal": "40.00",
                "tax_amount": "10.00",
                "total_amount": "50.00",
                "currency": "EUR",
            },
        )

        assert creation.status_code == 201
        expense_id = creation.json()["id"]

        # Verify the owner can retrieve the expense.
        owner_response = client.get(
            f"/expenses/{expense_id}",
            headers=owner_headers,
        )

        assert owner_response.status_code == 200
        assert owner_response.json()["id"] == expense_id
        assert owner_response.json()["total_amount"] == "50.00"

        # Verify unauthenticated access is rejected.
        unauthenticated_response = client.get(
            f"/expenses/{expense_id}"
        )

        assert unauthenticated_response.status_code == 401

        # Register a second user.
        other_registration = client.post(
            "/auth/register",
            json={
                "email": other_email,
                "full_name": "Other Expense Test User",
                "password": password,
            },
        )

        assert other_registration.status_code == 201
        other_user_id = other_registration.json()["id"]

        # Authenticate the second user.
        other_login = client.post(
            "/auth/login",
            json={
                "email": other_email,
                "password": password,
            },
        )

        assert other_login.status_code == 200

        other_headers = {
            "Authorization": (
                f"Bearer {other_login.json()['access_token']}"
            )
        }

        # Verify the second user cannot retrieve the owner's expense.
        forbidden_response = client.get(
            f"/expenses/{expense_id}",
            headers=other_headers,
        )

        assert forbidden_response.status_code == 404
        assert forbidden_response.json()["detail"] == "Expense not found."

        # Verify a nonexistent expense also returns 404.
        missing_response = client.get(
            f"/expenses/{uuid4()}",
            headers=owner_headers,
        )

        assert missing_response.status_code == 404

    finally:
        # Clean up database records in foreign-key-safe order.
        db = SessionLocal()

        try:
            if expense_id:
                expense = db.get(Expense, expense_id)
                if expense is not None:
                    db.delete(expense)
                    db.commit()

            if receipt_id:
                receipt = db.get(Receipt, receipt_id)
                if receipt is not None:
                    storage_key = receipt.storage_key
                    db.delete(receipt)
                    db.commit()

            if user_id:
                user = db.get(User, user_id)
                if user is not None:
                    db.delete(user)
                    db.commit()

            if other_user_id:
                other_user = db.get(User, other_user_id)
                if other_user is not None:
                    db.delete(other_user)
                    db.commit()

        finally:
            db.close()

        # Remove the uploaded receipt file.
        if storage_key:
            stored_file = settings.UPLOAD_DIRECTORY / storage_key
            stored_file.unlink(missing_ok=True)

def test_expense_listing_enforces_ownership_and_pagination():
    owner_email = f"expense-list-owner-{uuid4().hex}@example.com"
    other_email = f"expense-list-other-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    owner_id = None
    other_user_id = None
    receipt_ids = []
    expense_ids = []
    storage_keys = []

    try:
        # Register the first user.
        owner_registration = client.post(
            "/auth/register",
            json={
                "email": owner_email,
                "full_name": "Expense List Owner",
                "password": password,
            },
        )

        assert owner_registration.status_code == 201
        owner_id = owner_registration.json()["id"]

        # Authenticate the first user.
        owner_login = client.post(
            "/auth/login",
            json={
                "email": owner_email,
                "password": password,
            },
        )

        assert owner_login.status_code == 200

        owner_headers = {
            "Authorization": (
                f"Bearer {owner_login.json()['access_token']}"
            )
        }

        # Register the second user.
        other_registration = client.post(
            "/auth/register",
            json={
                "email": other_email,
                "full_name": "Other Expense List User",
                "password": password,
            },
        )

        assert other_registration.status_code == 201
        other_user_id = other_registration.json()["id"]

        # Authenticate the second user.
        other_login = client.post(
            "/auth/login",
            json={
                "email": other_email,
                "password": password,
            },
        )

        assert other_login.status_code == 200

        other_headers = {
            "Authorization": (
                f"Bearer {other_login.json()['access_token']}"
            )
        }

        # Helper to create an expense for a specified user.
        def create_test_expense(headers, filename, marker):
            pdf_content = (
                b"%PDF-1.7\n"
                + marker.encode()
                + b"\n%%EOF"
            )

            upload = client.post(
                "/receipts/upload",
                headers=headers,
                files={
                    "file": (
                        filename,
                        pdf_content,
                        "application/pdf",
                    )
                },
            )

            assert upload.status_code == 201

            receipt_id = upload.json()["id"]
            receipt_ids.append(receipt_id)

            creation = client.post(
                "/expenses",
                headers=headers,
                json={
                    "receipt_id": receipt_id,
                    "merchant_name": "Expense Listing Test Store",
                    "category": "Office supplies",
                    "subtotal": "40.00",
                    "tax_amount": "10.00",
                    "total_amount": "50.00",
                    "currency": "EUR",
                },
            )

            assert creation.status_code == 201

            expense_id = creation.json()["id"]
            expense_ids.append(expense_id)

            return expense_id

        # Create two expenses for the first user.
        owner_expense_one = create_test_expense(
            owner_headers,
            "owner-expense-one.pdf",
            f"owner-expense-one-{uuid4().hex}",
        )

        owner_expense_two = create_test_expense(
            owner_headers,
            "owner-expense-two.pdf",
            f"owner-expense-two-{uuid4().hex}",
        )

        # Create one expense for the second user.
        other_expense = create_test_expense(
            other_headers,
            "other-user-expense.pdf",
            f"other-user-expense-{uuid4().hex}",
        )

        # Verify the first user sees exactly their own expenses.
        owner_response = client.get(
            "/expenses",
            headers=owner_headers,
        )

        assert owner_response.status_code == 200

        owner_results = owner_response.json()
        owner_result_ids = {
            expense["id"] for expense in owner_results
        }

        assert len(owner_results) == 2
        assert owner_result_ids == {
            owner_expense_one,
            owner_expense_two,
        }
        assert other_expense not in owner_result_ids

        # Verify the second user sees only their own expense.
        other_response = client.get(
            "/expenses",
            headers=other_headers,
        )

        assert other_response.status_code == 200

        other_results = other_response.json()

        assert len(other_results) == 1
        assert other_results[0]["id"] == other_expense

        # Verify pagination.
        first_page = client.get(
            "/expenses?limit=1&offset=0",
            headers=owner_headers,
        )

        second_page = client.get(
            "/expenses?limit=1&offset=1",
            headers=owner_headers,
        )

        assert first_page.status_code == 200
        assert second_page.status_code == 200

        assert len(first_page.json()) == 1
        assert len(second_page.json()) == 1

        assert (
            first_page.json()[0]["id"]
            != second_page.json()[0]["id"]
        )

        # Verify unauthenticated access is rejected.
        unauthenticated_response = client.get("/expenses")

        assert unauthenticated_response.status_code == 401

        # Verify invalid pagination parameters are rejected.
        invalid_limit = client.get(
            "/expenses?limit=0",
            headers=owner_headers,
        )

        assert invalid_limit.status_code == 422

        invalid_offset = client.get(
            "/expenses?offset=-1",
            headers=owner_headers,
        )

        assert invalid_offset.status_code == 422

    finally:
        # Clean up database records in foreign-key-safe order.
        db = SessionLocal()

        try:
            for expense_id in expense_ids:
                expense = db.get(Expense, expense_id)

                if expense is not None:
                    db.delete(expense)

            db.commit()

            for receipt_id in receipt_ids:
                receipt = db.get(Receipt, receipt_id)

                if receipt is not None:
                    storage_keys.append(receipt.storage_key)
                    db.delete(receipt)

            db.commit()

            for user_id in (owner_id, other_user_id):
                if user_id:
                    user = db.get(User, user_id)

                    if user is not None:
                        db.delete(user)

            db.commit()

        finally:
            db.close()

        # Remove uploaded receipt files.
        for storage_key in storage_keys:
            stored_file = settings.UPLOAD_DIRECTORY / storage_key
            stored_file.unlink(missing_ok=True)

def test_expense_owner_can_submit_draft_expense():
    email = f"submit-test-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    receipt_id = None
    expense_id = None
    storage_key = None
    user_id = None

    registration = client.post(
        "/auth/register",
        json={
            "email": email,
            "full_name": "Submission Test User",
            "password": password,
        },
    )
    assert registration.status_code == 201
    user_id = registration.json()["id"]

    login = client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200

    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    pdf_content = b"%PDF-1.7\nReceiptWise submission test\n%%EOF"

    upload = client.post(
        "/receipts/upload",
        headers=headers,
        files={
            "file": (
                "submission-receipt.pdf",
                pdf_content,
                "application/pdf",
            )
        },
    )
    assert upload.status_code == 201

    receipt_id = upload.json()["id"]

    expense_response = client.post(
        "/expenses",
        headers=headers,
        json={
            "receipt_id": receipt_id,
            "merchant_name": "Submission Test Store",
            "category": "Meals",
            "subtotal": "20.00",
            "tax_amount": "4.00",
            "total_amount": "24.00",
            "currency": "EUR",
        },
    )
    assert expense_response.status_code == 201

    expense_id = expense_response.json()["id"]
    assert expense_response.json()["status"] == "draft"

    submission = client.post(
        f"/expenses/{expense_id}/submit",
        headers=headers,
    )

    assert submission.status_code == 200
    assert submission.json()["status"] == "submitted"

    db = SessionLocal()

    try:
        expense = db.get(Expense, expense_id)
        assert expense is not None
        assert expense.status == "submitted"

        audit_event = (
            db.query(AuditEvent)
            .filter(
                AuditEvent.entity_type == "expense",
                AuditEvent.entity_id == expense.id,
                AuditEvent.action == "expense_submitted",
            )
            .one()
        )

        assert str(audit_event.actor_id) == user_id
        assert audit_event.before_data == {"status": "draft"}
        assert audit_event.after_data == {"status": "submitted"}

        receipt = db.get(Receipt, receipt_id)
        assert receipt is not None
        storage_key = receipt.storage_key

    finally:
        if expense_id:
            db.query(AuditEvent).filter(
                AuditEvent.entity_id == expense_id,
                AuditEvent.entity_type == "expense",
            ).delete(synchronize_session=False)

            db.query(PolicyEvaluation).filter(
                PolicyEvaluation.expense_id == expense_id,
            ).delete(synchronize_session=False)

            db.query(FinancialValidation).filter(
                FinancialValidation.expense_id == expense_id,
            ).delete(synchronize_session=False)

            expense = db.get(Expense, expense_id)
            if expense is not None:
                db.delete(expense)

        if receipt_id:
            receipt = db.get(Receipt, receipt_id)
            if receipt is not None:
                db.delete(receipt)

        if user_id:
            user = db.get(User, user_id)
            if user is not None:
                db.delete(user)

        db.commit()
        db.close()

    if storage_key:
        (settings.UPLOAD_DIRECTORY / storage_key).unlink(missing_ok=True)

def test_user_cannot_submit_another_users_expense():
    owner_email = f"owner-{uuid4().hex}@example.com"
    other_email = f"other-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    receipt_id = None
    expense_id = None
    storage_key = None
    owner_id = None
    other_id = None

    try:
        owner_registration = client.post(
            "/auth/register",
            json={
                "email": owner_email,
                "full_name": "Expense Owner",
                "password": password,
            },
        )
        assert owner_registration.status_code == 201
        owner_id = owner_registration.json()["id"]

        other_registration = client.post(
            "/auth/register",
            json={
                "email": other_email,
                "full_name": "Other Employee",
                "password": password,
            },
        )
        assert other_registration.status_code == 201
        other_id = other_registration.json()["id"]

        owner_login = client.post(
            "/auth/login",
            json={"email": owner_email, "password": password},
        )
        assert owner_login.status_code == 200

        other_login = client.post(
            "/auth/login",
            json={"email": other_email, "password": password},
        )
        assert other_login.status_code == 200

        owner_headers = {
            "Authorization": f"Bearer {owner_login.json()['access_token']}"
        }

        other_headers = {
            "Authorization": f"Bearer {other_login.json()['access_token']}"
        }

        pdf_content = b"%PDF-1.7\nReceiptWise ownership test\n%%EOF"

        upload = client.post(
            "/receipts/upload",
            headers=owner_headers,
            files={
                "file": (
                    "ownership-receipt.pdf",
                    pdf_content,
                    "application/pdf",
                )
            },
        )
        assert upload.status_code == 201
        receipt_id = upload.json()["id"]

        expense_response = client.post(
            "/expenses",
            headers=owner_headers,
            json={
                "receipt_id": receipt_id,
                "merchant_name": "Ownership Test Store",
               "category": "Meals",
                "subtotal": "25.00",
                "tax_amount": "5.00",
                "total_amount": "30.00",
                "currency": "EUR",
            },
        )
        assert expense_response.status_code == 201
        expense_id = expense_response.json()["id"]

        submission = client.post(
            f"/expenses/{expense_id}/submit",
            headers=other_headers,
        )

        assert submission.status_code == 403
        assert submission.json()["detail"] == (
            "You cannot submit another user's expense."
        )

        db = SessionLocal()

        try:
            expense = db.get(Expense, expense_id)
            assert expense is not None
            assert expense.status == "draft"

            audit_events = (
                db.query(AuditEvent)
                .filter(
                    AuditEvent.entity_type == "expense",
                    AuditEvent.entity_id == expense.id,
                    AuditEvent.action == "expense_submitted",
                )
                .count()
            )

            assert audit_events == 0

            receipt = db.get(Receipt, receipt_id)
            assert receipt is not None
            storage_key = receipt.storage_key

        finally:
            db.close()

    finally:
        db = SessionLocal()

        try:
            if expense_id:
                db.query(AuditEvent).filter(
                    AuditEvent.entity_id == expense_id,
                    AuditEvent.entity_type == "expense",
                ).delete(synchronize_session=False)

                expense = db.get(Expense, expense_id)
                if expense is not None:
                    db.delete(expense)

            if receipt_id:
                receipt = db.get(Receipt, receipt_id)
                if receipt is not None:
                    db.delete(receipt)

            for user_id in (owner_id, other_id):
                if user_id:
                    user = db.get(User, user_id)
                    if user is not None:
                        db.delete(user)

            db.commit()

        finally:
            db.close()

        if storage_key:
            (settings.UPLOAD_DIRECTORY / storage_key).unlink(missing_ok=True)

def test_already_submitted_expense_cannot_be_submitted_again():
    email = f"resubmit-test-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    user_id = None
    receipt_id = None
    expense_id = None
    storage_key = None

    try:
        registration = client.post(
            "/auth/register",
            json={
                "email": email,
                "full_name": "Resubmission Test User",
                "password": password,
            },
        )
        assert registration.status_code == 201
        user_id = registration.json()["id"]

        login = client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200

        headers = {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }

        pdf_content = b"%PDF-1.7\nReceiptWise resubmission test\n%%EOF"

        upload = client.post(
            "/receipts/upload",
            headers=headers,
            files={
                "file": (
                    "resubmission-receipt.pdf",
                    pdf_content,
                    "application/pdf",
                )
            },
        )
        assert upload.status_code == 201
        receipt_id = upload.json()["id"]

        expense_response = client.post(
            "/expenses",
            headers=headers,
            json={
                "receipt_id": receipt_id,
                "merchant_name": "Resubmission Test Store",
                "category": "Meals",
                "subtotal": "25.00",
                "tax_amount": "5.00",
                "total_amount": "30.00",
                "currency": "EUR",
            },
        )
        assert expense_response.status_code == 201
        expense_id = expense_response.json()["id"]

        first_submission = client.post(
            f"/expenses/{expense_id}/submit",
            headers=headers,
        )
        assert first_submission.status_code == 200
        assert first_submission.json()["status"] == "submitted"

        second_submission = client.post(
            f"/expenses/{expense_id}/submit",
            headers=headers,
        )

        assert second_submission.status_code == 400
        assert second_submission.json()["detail"] == (
            "Only draft expenses can be submitted."
        )

        db = SessionLocal()

        try:
            expense = db.get(Expense, expense_id)
            assert expense is not None
            assert expense.status == "submitted"

            audit_count = (
                db.query(AuditEvent)
                .filter(
                    AuditEvent.entity_type == "expense",
                    AuditEvent.entity_id == expense.id,
                    AuditEvent.action == "expense_submitted",
                )
                .count()
            )
            assert audit_count == 1

            receipt = db.get(Receipt, receipt_id)
            assert receipt is not None
            storage_key = receipt.storage_key

        finally:
            db.close()

    finally:
        db = SessionLocal()

        try:
            if expense_id:
                db.query(AuditEvent).filter(
                    AuditEvent.entity_id == expense_id,
                    AuditEvent.entity_type == "expense",
                ).delete(synchronize_session=False)
                db.query(PolicyEvaluation).filter(
                    PolicyEvaluation.expense_id == expense_id,
                ).delete(synchronize_session=False)

                db.query(FinancialValidation).filter(
                    FinancialValidation.expense_id == expense_id,
                ).delete(synchronize_session=False)
                expense = db.get(Expense, expense_id)
                if expense is not None:
                    db.delete(expense)

            if receipt_id:
                receipt = db.get(Receipt, receipt_id)
                if receipt is not None:
                    db.delete(receipt)

            if user_id:
                user = db.get(User, user_id)
                if user is not None:
                    db.delete(user)

            db.commit()

        finally:
            db.close()

        if storage_key:
            (settings.UPLOAD_DIRECTORY / storage_key).unlink(missing_ok=True)

def test_unauthenticated_user_cannot_submit_expense():
    response = client.post(
        f"/expenses/{uuid4()}/submit"
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"


def test_policy_evaluation_accepts_compliant_office_expense():
    email = f"policy-test-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    user_id = None
    receipt_id = None
    expense_id = None
    storage_key = None

    try:
        # Register an employee.
        registration = client.post(
            "/auth/register",
            json={
                "email": email,
                "full_name": "Policy Evaluation Test User",
                "password": password,
            },
        )

        assert registration.status_code == 201
        user_id = registration.json()["id"]

        # Authenticate the employee.
        login = client.post(
            "/auth/login",
            json={
                "email": email,
                "password": password,
            },
        )

        assert login.status_code == 200

        headers = {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }

        # Upload a supporting PDF receipt.
        pdf_content = (
            b"%PDF-1.7\n"
            b"ReceiptWise policy evaluation test\n"
            b"%%EOF"
        )

        upload = client.post(
            "/receipts/upload",
            headers=headers,
            files={
                "file": (
                    "policy-test-receipt.pdf",
                    pdf_content,
                    "application/pdf",
                )
            },
        )

        assert upload.status_code == 201
        receipt_id = upload.json()["id"]

        # Create a €50 Office supplies expense.
        creation = client.post(
            "/expenses",
            headers=headers,
            json={
                "receipt_id": receipt_id,
                "merchant_name": "Policy Test Store",
                "category": "Office supplies",
                "subtotal": "45.00",
                "tax_amount": "5.00",
                "total_amount": "50.00",
                "currency": "EUR",
            },
        )

        assert creation.status_code == 201
        expense_id = creation.json()["id"]

        # Evaluate the expense against its active policy.
        db = SessionLocal()

        try:
            service = PolicyEvaluationService(db)

            evaluation = service.evaluate_expense(
                UUID(expense_id)
            )

            assert evaluation is not None
            assert evaluation.evaluation_result == "compliant"
            assert evaluation.policy_version == 1
            assert evaluation.expense_amount == Decimal("50.00")
            assert evaluation.currency == "EUR"

            # Verify the evaluation used the expected policy.
            assert evaluation.policy_rule.category == "Office supplies"
            assert evaluation.policy_rule.max_amount == Decimal("150.00")

            # Verify supporting evidence checks.
            details = evaluation.evaluation_details

            assert details["evidence_required"] is True
            assert details["evidence_available"] is True
            assert details["reasons"] == []

            assert all(
                details["evidence_checks"].values()
            )

            # Verify the evaluation was persisted.
            persisted = db.get(
                PolicyEvaluation,
                evaluation.id,
            )

            assert persisted is not None
            assert persisted.evaluation_result == "compliant"

            receipt = db.get(Receipt, receipt_id)
            assert receipt is not None
            storage_key = receipt.storage_key

        finally:
            db.close()

    finally:
        # Remove evaluation records before deleting expenses.
        db = SessionLocal()

        try:
            if expense_id:
                db.query(PolicyEvaluation).filter(
                    PolicyEvaluation.expense_id == UUID(expense_id)
                ).delete(synchronize_session=False)

                expense = db.get(Expense, UUID(expense_id))

                if expense is not None:
                    db.delete(expense)

            if receipt_id:
                receipt = db.get(Receipt, UUID(receipt_id))

                if receipt is not None:
                    storage_key = receipt.storage_key
                    db.delete(receipt)

            if user_id:
                user = db.get(User, UUID(user_id))

                if user is not None:
                    db.delete(user)

            db.commit()

        finally:
            db.close()

        if storage_key:
            stored_file = settings.UPLOAD_DIRECTORY / storage_key
            stored_file.unlink(missing_ok=True)


def test_policy_evaluation_rejects_expense_above_category_limit():
    email = f"policy-limit-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    user_id = None
    receipt_id = None
    expense_id = None
    storage_key = None

    try:
        # Register an employee.
        registration = client.post(
            "/auth/register",
            json={
                "email": email,
                "full_name": "Policy Limit Test User",
                "password": password,
            },
        )

        assert registration.status_code == 201
        user_id = registration.json()["id"]

        # Authenticate the employee.
        login = client.post(
            "/auth/login",
            json={
                "email": email,
                "password": password,
            },
        )

        assert login.status_code == 200

        headers = {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }

        # Upload supporting receipt evidence.
        pdf_content = (
            b"%PDF-1.7\n"
            b"ReceiptWise policy limit test\n"
            b"%%EOF"
        )

        upload = client.post(
            "/receipts/upload",
            headers=headers,
            files={
                "file": (
                    "policy-limit-receipt.pdf",
                    pdf_content,
                    "application/pdf",
                )
            },
        )

        assert upload.status_code == 201
        receipt_id = upload.json()["id"]

        # Create an expense above the €150 Office supplies limit.
        creation = client.post(
            "/expenses",
            headers=headers,
            json={
                "receipt_id": receipt_id,
                "merchant_name": "Policy Limit Test Store",
                "category": "Office supplies",
                "subtotal": "160.00",
                "tax_amount": "15.00",
                "total_amount": "175.00",
                "currency": "EUR",
            },
        )

        assert creation.status_code == 201
        expense_id = creation.json()["id"]

        # Evaluate the expense.
        db = SessionLocal()

        try:
            service = PolicyEvaluationService(db)

            evaluation = service.evaluate_expense(
                UUID(expense_id)
            )

            assert evaluation.evaluation_result == "non_compliant"
            assert evaluation.expense_amount == Decimal("175.00")
            assert evaluation.policy_version == 1

            assert evaluation.policy_rule.category == "Office supplies"
            assert evaluation.policy_rule.max_amount == Decimal("150.00")

            details = evaluation.evaluation_details

            assert details["evidence_available"] is True

            assert details["reasons"] == [
                "Expense exceeds the maximum permitted amount."
            ]

            # Verify that the evaluation was persisted.
            persisted = db.get(
                PolicyEvaluation,
                evaluation.id,
            )

            assert persisted is not None
            assert persisted.evaluation_result == "non_compliant"

            receipt = db.get(Receipt, receipt_id)
            assert receipt is not None
            storage_key = receipt.storage_key

        finally:
            db.close()

    finally:
        # Remove dependent records in the correct order.
        db = SessionLocal()

        try:
            if expense_id:
                db.query(PolicyEvaluation).filter(
                    PolicyEvaluation.expense_id == UUID(expense_id)
                ).delete(synchronize_session=False)

                expense = db.get(Expense, UUID(expense_id))

                if expense is not None:
                    db.delete(expense)

            if receipt_id:
                receipt = db.get(Receipt, UUID(receipt_id))

                if receipt is not None:
                    storage_key = receipt.storage_key
                    db.delete(receipt)

            if user_id:
                user = db.get(User, UUID(user_id))

                if user is not None:
                    db.delete(user)

            db.commit()

        finally:
            db.close()

        if storage_key:
            stored_file = settings.UPLOAD_DIRECTORY / storage_key
            stored_file.unlink(missing_ok=True)


def test_financial_validation_passes_when_amounts_are_consistent():
    email = f"financial-test-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    user_id = None
    receipt_id = None
    expense_id = None
    storage_key = None

    try:
        # Register an employee.
        registration = client.post(
            "/auth/register",
            json={
                "email": email,
                "full_name": "Financial Validation Test User",
                "password": password,
            },
        )

        assert registration.status_code == 201
        user_id = registration.json()["id"]

        # Authenticate the employee.
        login = client.post(
            "/auth/login",
            json={
                "email": email,
                "password": password,
            },
        )

        assert login.status_code == 200

        headers = {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }

        # Upload a supporting PDF receipt.
        pdf_content = (
            b"%PDF-1.7\n"
            b"ReceiptWise financial validation test\n"
            b"%%EOF"
        )

        upload = client.post(
            "/receipts/upload",
            headers=headers,
            files={
                "file": (
                    "financial-test-receipt.pdf",
                    pdf_content,
                    "application/pdf",
                )
            },
        )

        assert upload.status_code == 201
        receipt_id = upload.json()["id"]

        # Create an expense with consistent amounts.
        creation = client.post(
            "/expenses",
            headers=headers,
            json={
                "receipt_id": receipt_id,
                "merchant_name": "Financial Test Store",
                "category": "Office supplies",
                "subtotal": "45.00",
                "tax_amount": "5.00",
                "total_amount": "50.00",
                "currency": "EUR",
            },
        )

        assert creation.status_code == 201
        expense_id = creation.json()["id"]

        # Perform financial validation.
        db = SessionLocal()

        try:
            service = FinancialValidationService(db)

            validation = service.validate_expense(
                UUID(expense_id)
            )

            assert validation.validation_status == "passed"
            assert validation.subtotal_calculated == Decimal("45.00")
            assert validation.tax_calculated == Decimal("5.00")
            assert validation.expected_total == Decimal("50.00")
            assert validation.extracted_total == Decimal("50.00")
            assert validation.discrepancy == Decimal("0.00")

            # Verify calculation details.
            details = validation.validation_details

            assert details["currency"] == "EUR"
            assert details["expected_total"] == "50.00"
            assert details["extracted_total"] == "50.00"

            # Verify that the result was persisted.
            persisted = db.get(
                FinancialValidation,
                validation.id,
            )

            assert persisted is not None
            assert persisted.validation_status == "passed"

            receipt = db.get(Receipt, receipt_id)
            assert receipt is not None
            storage_key = receipt.storage_key

        finally:
            db.close()

    finally:
        # Remove validation records before deleting the expense.
        db = SessionLocal()

        try:
            if expense_id:
                db.query(FinancialValidation).filter(
                    FinancialValidation.expense_id == UUID(expense_id)
                ).delete(synchronize_session=False)

                expense = db.get(Expense, UUID(expense_id))

                if expense is not None:
                    db.delete(expense)

            if receipt_id:
                receipt = db.get(Receipt, UUID(receipt_id))

                if receipt is not None:
                    storage_key = receipt.storage_key
                    db.delete(receipt)

            if user_id:
                user = db.get(User, UUID(user_id))

                if user is not None:
                    db.delete(user)

            db.commit()

        finally:
            db.close()

        if storage_key:
            stored_file = settings.UPLOAD_DIRECTORY / storage_key
            stored_file.unlink(missing_ok=True)


def test_financial_validation_fails_when_amounts_do_not_match():
    email = f"financial-fail-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    user_id = None
    receipt_id = None
    expense_id = None
    storage_key = None

    try:
        # Register an employee.
        registration = client.post(
            "/auth/register",
            json={
                "email": email,
                "full_name": "Financial Mismatch Test User",
                "password": password,
            },
        )

        assert registration.status_code == 201
        user_id = registration.json()["id"]

        # Authenticate the employee.
        login = client.post(
            "/auth/login",
            json={
                "email": email,
                "password": password,
            },
        )

        assert login.status_code == 200

        headers = {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }

        # Upload a supporting PDF receipt.
        pdf_content = (
            b"%PDF-1.7\n"
            b"ReceiptWise financial mismatch test\n"
            b"%%EOF"
        )

        upload = client.post(
            "/receipts/upload",
            headers=headers,
            files={
                "file": (
                    "financial-mismatch-receipt.pdf",
                    pdf_content,
                    "application/pdf",
                )
            },
        )

        assert upload.status_code == 201
        receipt_id = upload.json()["id"]

        # Create a valid expense initially.
        creation = client.post(
            "/expenses",
            headers=headers,
            json={
                "receipt_id": receipt_id,
                "merchant_name": "Financial Mismatch Test Store",
                "category": "Office supplies",
                "subtotal": "45.00",
                "tax_amount": "5.00",
                "total_amount": "50.00",
                "currency": "EUR",
            },
        )

        assert creation.status_code == 201
        expense_id = creation.json()["id"]

        db = SessionLocal()

        try:
            # Simulate a changed extracted total.
            expense = db.get(Expense, UUID(expense_id))

            assert expense is not None

            expense.total_amount = Decimal("55.00")
            db.commit()

            # Validate the changed expense.
            service = FinancialValidationService(db)

            validation = service.validate_expense(
                UUID(expense_id)
            )

            assert validation.validation_status == "failed"
            assert validation.subtotal_calculated == Decimal("45.00")
            assert validation.tax_calculated == Decimal("5.00")
            assert validation.expected_total == Decimal("50.00")
            assert validation.extracted_total == Decimal("55.00")
            assert validation.discrepancy == Decimal("5.00")

            # Verify persisted validation details.
            details = validation.validation_details

            assert details["expected_total"] == "50.00"
            assert details["extracted_total"] == "55.00"
            assert details["discrepancy"] == "5.00"

            persisted = db.get(
                FinancialValidation,
                validation.id,
            )

            assert persisted is not None
            assert persisted.validation_status == "failed"

            receipt = db.get(Receipt, receipt_id)
            assert receipt is not None
            storage_key = receipt.storage_key

        finally:
            db.close()

    finally:
        # Remove validation records before deleting the expense.
        db = SessionLocal()

        try:
            if expense_id:
                db.query(FinancialValidation).filter(
                    FinancialValidation.expense_id == UUID(expense_id)
                ).delete(synchronize_session=False)

                expense = db.get(Expense, UUID(expense_id))

                if expense is not None:
                    db.delete(expense)

            if receipt_id:
                receipt = db.get(Receipt, UUID(receipt_id))

                if receipt is not None:
                    storage_key = receipt.storage_key
                    db.delete(receipt)

            if user_id:
                user = db.get(User, UUID(user_id))

                if user is not None:
                    db.delete(user)

            db.commit()

        finally:
            db.close()

        if storage_key:
            stored_file = settings.UPLOAD_DIRECTORY / storage_key
            stored_file.unlink(missing_ok=True)


def test_financial_validation_is_incomplete_when_tax_is_missing():
    email = f"financial-incomplete-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    user_id = None
    receipt_id = None
    expense_id = None
    storage_key = None

    try:
        # Register an employee.
        registration = client.post(
            "/auth/register",
            json={
                "email": email,
                "full_name": "Financial Incomplete Test User",
                "password": password,
            },
        )

        assert registration.status_code == 201
        user_id = registration.json()["id"]

        # Authenticate the employee.
        login = client.post(
            "/auth/login",
            json={
                "email": email,
                "password": password,
            },
        )

        assert login.status_code == 200

        headers = {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }

        # Upload a supporting PDF receipt.
        pdf_content = (
            b"%PDF-1.7\n"
            b"ReceiptWise incomplete financial test\n"
            b"%%EOF"
        )

        upload = client.post(
            "/receipts/upload",
            headers=headers,
            files={
                "file": (
                    "financial-incomplete-receipt.pdf",
                    pdf_content,
                    "application/pdf",
                )
            },
        )

        assert upload.status_code == 201
        receipt_id = upload.json()["id"]

        # Create an expense with a missing tax amount.
        creation = client.post(
            "/expenses",
            headers=headers,
            json={
                "receipt_id": receipt_id,
                "merchant_name": "Financial Incomplete Test Store",
                "category": "Office supplies",
                "subtotal": "45.00",
                "total_amount": "50.00",
                "currency": "EUR",
            },
        )

        assert creation.status_code == 201
        expense_id = creation.json()["id"]

        db = SessionLocal()

        try:
            service = FinancialValidationService(db)

            validation = service.validate_expense(
                UUID(expense_id)
            )

            assert validation.validation_status == "incomplete"
            assert validation.subtotal_calculated == Decimal("45.00")
            assert validation.tax_calculated == Decimal("0.00")
            assert validation.expected_total == Decimal("45.00")
            assert validation.extracted_total == Decimal("50.00")
            assert validation.discrepancy == Decimal("5.00")

            details = validation.validation_details

            assert details["reason"] == (
                "Required financial information is missing."
            )
            assert details["missing_fields"] == ["tax_amount"]

            persisted = db.get(
                FinancialValidation,
                validation.id,
            )

            assert persisted is not None
            assert persisted.validation_status == "incomplete"

            receipt = db.get(Receipt, UUID(receipt_id))
            assert receipt is not None
            storage_key = receipt.storage_key

        finally:
            db.close()

    finally:
        # Remove validation records before deleting the expense.
        db = SessionLocal()

        try:
            if expense_id:
                db.query(FinancialValidation).filter(
                    FinancialValidation.expense_id == UUID(expense_id)
                ).delete(synchronize_session=False)

                expense = db.get(Expense, UUID(expense_id))

                if expense is not None:
                    db.delete(expense)

            if receipt_id:
                receipt = db.get(Receipt, UUID(receipt_id))

                if receipt is not None:
                    storage_key = receipt.storage_key
                    db.delete(receipt)

            if user_id:
                user = db.get(User, UUID(user_id))

                if user is not None:
                    db.delete(user)

            db.commit()

        finally:
            db.close()

        if storage_key:
            stored_file = settings.UPLOAD_DIRECTORY / storage_key
            stored_file.unlink(missing_ok=True)


def test_submission_is_blocked_when_financial_validation_is_incomplete():
    email = f"blocked-submit-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    user_id = None
    receipt_id = None
    expense_id = None
    storage_key = None

    try:
        registration = client.post(
            "/auth/register",
            json={
                "email": email,
                "full_name": "Blocked Submission Test User",
                "password": password,
            },
        )

        assert registration.status_code == 201
        user_id = registration.json()["id"]

        login = client.post(
            "/auth/login",
            json={
                "email": email,
                "password": password,
            },
        )

        assert login.status_code == 200

        headers = {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }

        pdf_content = (
            b"%PDF-1.7\n"
            b"ReceiptWise blocked submission test\n"
            b"%%EOF"
        )

        upload = client.post(
            "/receipts/upload",
            headers=headers,
            files={
                "file": (
                    "blocked-submission-receipt.pdf",
                    pdf_content,
                    "application/pdf",
                )
            },
        )

        assert upload.status_code == 201
        receipt_id = upload.json()["id"]

        creation = client.post(
            "/expenses",
            headers=headers,
            json={
                "receipt_id": receipt_id,
                "merchant_name": "Blocked Submission Test Store",
                "category": "Office supplies",
                "subtotal": "45.00",
                "total_amount": "50.00",
                "currency": "EUR",
            },
        )

        assert creation.status_code == 201
        expense_id = creation.json()["id"]

        submission = client.post(
            f"/expenses/{expense_id}/submit",
            headers=headers,
        )

        assert submission.status_code == 400
        assert submission.json()["detail"] == (
            "Expense cannot be submitted: financial validation "
            "is incomplete."
        )

        db = SessionLocal()

        try:
            expense = db.get(Expense, UUID(expense_id))

            assert expense is not None
            assert expense.status == "draft"

            validation = (
                db.query(FinancialValidation)
                .filter(
                    FinancialValidation.expense_id == UUID(expense_id)
                )
                .one()
            )

            assert validation.validation_status == "incomplete"

            policy_count = (
                db.query(PolicyEvaluation)
                .filter(
                    PolicyEvaluation.expense_id == UUID(expense_id)
                )
                .count()
            )

            assert policy_count == 0

            audit_count = (
                db.query(AuditEvent)
                .filter(
                    AuditEvent.entity_type == "expense",
                    AuditEvent.entity_id == UUID(expense_id),
                    AuditEvent.action == "expense_submitted",
                )
                .count()
            )

            assert audit_count == 0

            receipt = db.get(Receipt, UUID(receipt_id))
            assert receipt is not None
            storage_key = receipt.storage_key

        finally:
            db.close()

    finally:
        db = SessionLocal()

        try:
            if expense_id:
                db.query(AuditEvent).filter(
                    AuditEvent.entity_type == "expense",
                    AuditEvent.entity_id == UUID(expense_id),
                ).delete(synchronize_session=False)

                db.query(PolicyEvaluation).filter(
                    PolicyEvaluation.expense_id == UUID(expense_id),
                ).delete(synchronize_session=False)

                db.query(FinancialValidation).filter(
                    FinancialValidation.expense_id == UUID(expense_id),
                ).delete(synchronize_session=False)

                expense = db.get(Expense, UUID(expense_id))

                if expense is not None:
                    db.delete(expense)

            if receipt_id:
                receipt = db.get(Receipt, UUID(receipt_id))

                if receipt is not None:
                    storage_key = receipt.storage_key
                    db.delete(receipt)

            if user_id:
                user = db.get(User, UUID(user_id))

                if user is not None:
                    db.delete(user)

            db.commit()

        finally:
            db.close()

        if storage_key:
            stored_file = settings.UPLOAD_DIRECTORY / storage_key
            stored_file.unlink(missing_ok=True)


def test_submission_is_blocked_when_policy_evaluation_is_non_compliant():
    email = f"policy-blocked-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    user_id = None
    receipt_id = None
    expense_id = None
    storage_key = None

    try:
        registration = client.post(
            "/auth/register",
            json={
                "email": email,
                "full_name": "Policy Blocked Test User",
                "password": password,
            },
        )

        assert registration.status_code == 201
        user_id = registration.json()["id"]

        login = client.post(
            "/auth/login",
            json={
                "email": email,
                "password": password,
            },
        )

        assert login.status_code == 200

        headers = {
            "Authorization": f"Bearer {login.json()['access_token']}"
        }

        pdf_content = (
            b"%PDF-1.7\n"
            b"ReceiptWise policy blocked submission test\n"
            b"%%EOF"
        )

        upload = client.post(
            "/receipts/upload",
            headers=headers,
            files={
                "file": (
                    "policy-blocked-receipt.pdf",
                    pdf_content,
                    "application/pdf",
                )
            },
        )

        assert upload.status_code == 201
        receipt_id = upload.json()["id"]

        creation = client.post(
            "/expenses",
            headers=headers,
            json={
                "receipt_id": receipt_id,
                "merchant_name": "Policy Blocked Test Store",
                "category": "Office supplies",
                "subtotal": "160.00",
                "tax_amount": "15.00",
                "total_amount": "175.00",
                "currency": "EUR",
            },
        )

        assert creation.status_code == 201
        expense_id = creation.json()["id"]

        submission = client.post(
            f"/expenses/{expense_id}/submit",
            headers=headers,
        )

        assert submission.status_code == 400
        assert submission.json()["detail"] == (
            "Expense cannot be submitted: policy evaluation "
            "is non_compliant."
        )

        db = SessionLocal()

        try:
            expense = db.get(Expense, UUID(expense_id))

            assert expense is not None
            assert expense.status == "draft"

            financial_validation = (
                db.query(FinancialValidation)
                .filter(
                    FinancialValidation.expense_id == UUID(expense_id)
                )
                .one()
            )

            assert financial_validation.validation_status == "passed"

            policy_evaluation = (
                db.query(PolicyEvaluation)
                .filter(
                    PolicyEvaluation.expense_id == UUID(expense_id)
                )
                .one()
            )

            assert policy_evaluation.evaluation_result == "non_compliant"
            assert policy_evaluation.policy_version == 1
            assert (
                "Expense exceeds the maximum permitted amount."
                in policy_evaluation.evaluation_details["reasons"]
            )

            audit_count = (
                db.query(AuditEvent)
                .filter(
                    AuditEvent.entity_type == "expense",
                    AuditEvent.entity_id == UUID(expense_id),
                    AuditEvent.action == "expense_submitted",
                )
                .count()
            )

            assert audit_count == 0

            receipt = db.get(Receipt, UUID(receipt_id))
            assert receipt is not None
            storage_key = receipt.storage_key

        finally:
            db.close()

    finally:
        db = SessionLocal()

        try:
            if expense_id:
                db.query(AuditEvent).filter(
                    AuditEvent.entity_type == "expense",
                    AuditEvent.entity_id == UUID(expense_id),
                ).delete(synchronize_session=False)

                db.query(PolicyEvaluation).filter(
                    PolicyEvaluation.expense_id == UUID(expense_id),
                ).delete(synchronize_session=False)

                db.query(FinancialValidation).filter(
                    FinancialValidation.expense_id == UUID(expense_id),
                ).delete(synchronize_session=False)

                expense = db.get(Expense, UUID(expense_id))

                if expense is not None:
                    db.delete(expense)

            if receipt_id:
                receipt = db.get(Receipt, UUID(receipt_id))

                if receipt is not None:
                    storage_key = receipt.storage_key
                    db.delete(receipt)

            if user_id:
                user = db.get(User, UUID(user_id))

                if user is not None:
                    db.delete(user)

            db.commit()

        finally:
            db.close()

        if storage_key:
            stored_file = settings.UPLOAD_DIRECTORY / storage_key
            stored_file.unlink(missing_ok=True)
