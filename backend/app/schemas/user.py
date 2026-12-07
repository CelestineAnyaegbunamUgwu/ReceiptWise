from datetime import datetime
from uuid import UUID

from pydantic import EmailStr, Field, SecretStr

from app.schemas.base import BaseSchema


class UserCreate(BaseSchema):
    """
    Schema for registering a new ReceiptWise user.
    """

    email: EmailStr

    full_name: str = Field(
        min_length=2,
        max_length=150
    )

    password: SecretStr = Field(
        min_length=12,
        max_length=128
    )


class UserLogin(BaseSchema):
    """
    Schema for authenticating an existing user.
    """

    email: EmailStr

    password: SecretStr = Field(
        min_length=1,
        max_length=128
    )


class UserResponse(BaseSchema):
    """
    Public user information returned by the API.
    """

    id: UUID
    email: EmailStr
    full_name: str
    is_active: bool
    created_at: datetime