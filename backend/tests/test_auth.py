from datetime import datetime, timedelta, timezone
from app.security.token import create_access_token
from uuid import UUID, uuid4
from fastapi.security import HTTPAuthorizationCredentials
from app.security.dependencies import get_current_user
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import SessionLocal
from app.main import app
from app.models import Role, User, UserRole

client = TestClient(app)


@pytest.fixture
def registered_user():
    email = f"auth-test-{uuid4().hex}@example.com"
    password = "ReceiptWise-Test-Password-2026!"

    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "full_name": "ReceiptWise Test User",
            "password": password,
        },
    )

    assert response.status_code == 201

    user_data = response.json()

    yield {
        "email": email,
        "password": password,
        "user_id": user_data["id"],
        "response": user_data,
    }

    db = SessionLocal()
    try:
        user = db.scalar(
            select(User).where(User.email == email)
        )
        if user is not None:
            db.delete(user)
            db.commit()
    finally:
        db.close()


def test_registration_returns_safe_user_data(registered_user):
    data = registered_user["response"]

    assert data["email"] == registered_user["email"]
    assert data["full_name"] == "ReceiptWise Test User"
    assert data["is_active"] is True
    assert "id" in data
    assert "created_at" in data

    assert "password" not in data
    assert "hashed_password" not in data


def test_duplicate_registration_is_rejected(registered_user):
    response = client.post(
        "/auth/register",
        json={
            "email": registered_user["email"],
            "full_name": "ReceiptWise Test User",
            "password": registered_user["password"],
        },
    )

    assert response.status_code == 409


def test_login_returns_access_token(registered_user):
    response = client.post(
        "/auth/login",
        json={
            "email": registered_user["email"],
            "password": registered_user["password"],
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert isinstance(data["access_token"], str)
    assert len(data["access_token"]) > 0
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == 1800


def test_login_rejects_invalid_password(registered_user):
    response = client.post(
        "/auth/login",
        json={
            "email": registered_user["email"],
            "password": "Wrong-Password-2026!",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password."
def test_valid_token_authenticates_registered_user(registered_user):
    token_response = client.post(
        "/auth/login",
        json={
            "email": registered_user["email"],
            "password": registered_user["password"],
        },
    )

    assert token_response.status_code == 200

    token = token_response.json()["access_token"]

    db = SessionLocal()
    try:
        user = db.get(User, registered_user["user_id"])
        assert user is not None
        credentials = HTTPAuthorizationCredentials(
          scheme="Bearer",
          credentials=token,
        )
        authenticated_user = get_current_user(
            credentials=credentials,
            db=db,
        )

        assert authenticated_user.id == user.id
        assert authenticated_user.email == user.email
    finally:
        db.close()


def test_invalid_token_is_rejected(registered_user):
    from fastapi import HTTPException

    user_id = UUID(registered_user["user_id"])
    valid_token = create_access_token(user_id)

    # Change the signature so the token is invalid.
    invalid_token = valid_token[:-5] + "abcde"

    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=invalid_token,
    )

    db = SessionLocal()
    try:
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(
                credentials=credentials,
                db=db,
            )

        assert exc_info.value.status_code == 401
        assert exc_info.value.headers["WWW-Authenticate"] == "Bearer"
    finally:
        db.close()


def test_expired_token_is_rejected(registered_user):
    import jwt

    from fastapi import HTTPException
    from app.config import settings
    from app.security.token import ALGORITHM

    user_id = UUID(registered_user["user_id"])
    now = datetime.now(timezone.utc)

    expired_token = jwt.encode(
        {
            "sub": str(user_id),
            "iat": now - timedelta(minutes=60),
            "exp": now - timedelta(minutes=30),
        },
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )

    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=expired_token,
    )

    db = SessionLocal()
    try:
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(
                credentials=credentials,
                db=db,
            )

        assert exc_info.value.status_code == 401
    finally:
        db.close()


def test_inactive_user_is_rejected(registered_user):
    from fastapi import HTTPException

    user_id = UUID(registered_user["user_id"])
    token = create_access_token(user_id)

    credentials = HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=token,
    )

    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        assert user is not None

        user.is_active = False
        db.commit()

        with pytest.raises(HTTPException) as exc_info:
            get_current_user(
                credentials=credentials,
                db=db,
            )

        assert exc_info.value.status_code == 401
    finally:
        db.close()


def test_registration_assigns_only_employee_role(registered_user):
    db = SessionLocal()

    try:
        user = db.get(User, registered_user["user_id"])

        assert user is not None

        assigned_roles = (
            db.query(Role.name)
            .join(UserRole, UserRole.role_id == Role.id)
            .filter(UserRole.user_id == user.id)
            .all()
        )

        role_names = {role_name for (role_name,) in assigned_roles}

        assert role_names == {"Employee"}
        assert "Approver" not in role_names
        assert "Administrator" not in role_names

    finally:
        db.close()
