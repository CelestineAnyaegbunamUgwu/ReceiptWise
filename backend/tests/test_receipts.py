
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models import Receipt, User


client = TestClient(app)


@pytest.fixture
def authenticated_user():
    email = f"receipt-test-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    registration = client.post(
        "/auth/register",
        json={
            "email": email,
            "full_name": "Receipt Upload Test User",
            "password": password,
        },
    )
    assert registration.status_code == 201

    login = client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200

    user_data = registration.json()

    yield {
        "email": email,
        "user_id": user_data["id"],
        "token": login.json()["access_token"],
    }

    db = SessionLocal()
    storage_key = None

    try:
        user = db.scalar(
            select(User).where(User.email == email)
        )

        if user is not None:
            receipt = db.scalar(
                select(Receipt).where(
                    Receipt.uploaded_by == user.id
                )
            )

            if receipt is not None:
                storage_key = receipt.storage_key
                db.delete(receipt)
                db.commit()

            db.delete(user)
            db.commit()
    finally:
        db.close()

    if storage_key:
        stored_file = settings.UPLOAD_DIRECTORY / storage_key
        stored_file.unlink(missing_ok=True)


def test_authenticated_pdf_upload(authenticated_user):
    pdf_content = (
        b"%PDF-1.7\n"
        b"ReceiptWise test receipt\n"
        b"%%EOF"
    )

    response = client.post(
        "/receipts/upload",
        headers={
            "Authorization": f"Bearer {authenticated_user['token']}"
        },
        files={
            "file": (
                "test-receipt.pdf",
                pdf_content,
                "application/pdf",
            )
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["id"]
    assert data["original_filename"] == "test-receipt.pdf"
    assert data["content_type"] == "application/pdf"
    assert data["file_size"] == len(pdf_content)
    assert data["status"] == "uploaded"

    assert "storage_key" not in data
    assert "sha256_hash" not in data

    db = SessionLocal()
    try:
        receipt = db.get(Receipt, data["id"])

        assert receipt is not None
        assert str(receipt.uploaded_by) == authenticated_user["user_id"]

        stored_file = settings.UPLOAD_DIRECTORY / receipt.storage_key
        assert stored_file.exists()
    finally:
        db.close()
