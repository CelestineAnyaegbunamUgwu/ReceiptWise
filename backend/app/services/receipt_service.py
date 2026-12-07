import re
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import Receipt
from app.repositories import ReceiptRepository


class ReceiptService:
    """
    Handles receipt creation, duplicate detection and retrieval.
    """

    def __init__(self, db: Session) -> None:
        self.db = db
        self.receipt_repository = ReceiptRepository(db)

    def create_receipt(
        self,
        uploaded_by: UUID,
        original_filename: str,
        storage_key: str,
        content_type: str,
        file_size: int,
        sha256_hash: str
    ) -> Receipt:
        """
        Create a receipt record and detect previously uploaded files.
        """

        original_filename = original_filename.strip()
        storage_key = storage_key.strip()
        content_type = content_type.strip().lower()
        sha256_hash = sha256_hash.strip().lower()

        if not original_filename:
            raise ValueError("Original filename is required.")

        if not storage_key:
            raise ValueError("Storage key is required.")

        if not content_type:
            raise ValueError("Content type is required.")

        if file_size <= 0:
            raise ValueError("File size must be greater than zero.")

        if not re.fullmatch(r"[a-f0-9]{64}", sha256_hash):
            raise ValueError("A valid SHA-256 hash is required.")

        existing_receipt = (
            self.receipt_repository.get_by_sha256_hash(
                sha256_hash
            )
        )

        receipt = Receipt(
            uploaded_by=uploaded_by,
            original_filename=original_filename,
            storage_key=storage_key,
            content_type=content_type,
            file_size=file_size,
            sha256_hash=sha256_hash,
            duplicate_of_receipt_id=(
                existing_receipt.id if existing_receipt else None
            ),
            status="duplicate" if existing_receipt else "uploaded"
        )

        try:
            self.receipt_repository.create(receipt)
            self.db.commit()
            self.db.refresh(receipt)
            return receipt

        except Exception:
            self.db.rollback()
            raise

    def get_receipt(self, receipt_id: UUID) -> Receipt | None:
        """Retrieve a receipt by its ID."""

        return self.receipt_repository.get_by_id(receipt_id)

    def get_by_sha256_hash(
        self,
        sha256_hash: str
    ) -> Receipt | None:
        """Retrieve a receipt using its SHA-256 hash."""

        return self.receipt_repository.get_by_sha256_hash(
            sha256_hash.strip().lower()
        )

    def get_by_storage_key(
        self,
        storage_key: str
    ) -> Receipt | None:
        """Retrieve a receipt using its storage key."""

        return self.receipt_repository.get_by_storage_key(
            storage_key.strip()
        )

    def get_by_status(
        self,
        status: str,
        limit: int = 100,
        offset: int = 0
    ) -> list[Receipt]:
        """Retrieve receipts filtered by processing status."""

        return self.receipt_repository.get_by_status(
            status,
            limit,
            offset
        )

    def get_by_uploader(
        self,
        uploaded_by: UUID,
        limit: int = 100,
        offset: int = 0
    ) -> list[Receipt]:
        """
        Retrieve receipts uploaded by a specific user.
        """

        return self.receipt_repository.get_by_uploader(
            uploaded_by,
            limit,
            offset
        )
