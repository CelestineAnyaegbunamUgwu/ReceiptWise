from uuid import UUID

from sqlalchemy import select

from app.models import Receipt
from app.repositories.base import BaseRepository


class ReceiptRepository(BaseRepository[Receipt]):
    """
    Repository providing database operations specific to receipts.
    """

    def __init__(self, db):
        super().__init__(db, Receipt)

    def get_by_sha256_hash(self, sha256_hash: str) -> Receipt | None:
        """
        Retrieve a receipt using its SHA-256 file hash.
        """

        statement = select(Receipt).where(
            Receipt.sha256_hash == sha256_hash
        )

        return self.db.scalars(statement).first()

    def get_by_storage_key(self, storage_key: str) -> Receipt | None:
        """
        Retrieve a receipt using its storage identifier.
        """

        statement = select(Receipt).where(
            Receipt.storage_key == storage_key
        )

        return self.db.scalars(statement).first()

    def get_by_status(
        self,
        status: str,
        limit: int = 100,
        offset: int = 0
    ) -> list[Receipt]:
        """
        Retrieve receipts filtered by processing status.
        """

        if limit <= 0:
            raise ValueError("Limit must be greater than zero.")

        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        statement = (
            select(Receipt)
            .where(Receipt.status == status)
            .order_by(Receipt.uploaded_at.desc())
            .limit(limit)
            .offset(offset)
        )

        return list(self.db.scalars(statement).all())

    def get_by_uploader(
        self,
        uploaded_by: UUID,
        limit: int = 100,
        offset: int = 0
    ) -> list[Receipt]:
        """
        Retrieve receipts uploaded by a specific user.
        """

        if limit <= 0:
            raise ValueError("Limit must be greater than zero.")

        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        statement = (
            select(Receipt)
            .where(Receipt.uploaded_by == uploaded_by)
            .order_by(Receipt.uploaded_at.desc())
            .limit(limit)
            .offset(offset)
        )

        return list(self.db.scalars(statement).all())