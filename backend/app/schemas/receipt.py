from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.schemas.base import BaseSchema


class ReceiptCreate(BaseSchema):
    """
    Schema for receipt upload metadata.

    The authenticated user identity will be supplied by the backend,
    not by the client.
    """

    original_filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=100)
    file_size: int = Field(gt=0)


class ReceiptResponse(BaseSchema):
    """
    Public receipt information returned by the API.

    Internal storage keys and SHA-256 hashes are deliberately excluded.
    """

    id: UUID
    original_filename: str
    content_type: str
    file_size: int
    status: str
    duplicate_of_receipt_id: UUID | None
    uploaded_at: datetime