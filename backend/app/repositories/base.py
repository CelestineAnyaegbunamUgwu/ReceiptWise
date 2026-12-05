
from typing import Generic, TypeVar
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import Base


# Generic type representing any ReceiptWise SQLAlchemy model.
ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """
    Generic repository providing reusable database operations.

    Individual repositories inherit from this class and supply
    their respective SQLAlchemy model.
    """

    def __init__(
        self,
        db: Session,
        model: type[ModelType]
    ) -> None:
        self.db = db
        self.model = model

    def get_by_id(self, record_id: UUID) -> ModelType | None:
        """
        Retrieve a database record using its UUID primary key.
        """
        return self.db.get(self.model, record_id)

    def get_all(
        self,
        limit: int = 100,
        offset: int = 0
    ) -> list[ModelType]:
        """
        Retrieve records with pagination.
        """

        if limit <= 0:
            raise ValueError("Limit must be greater than zero.")

        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        statement = (
            select(self.model)
            .limit(limit)
            .offset(offset)
        )

        return list(self.db.scalars(statement).all())

    def create(self, record: ModelType) -> ModelType:
        """
        Add a new record to the current database transaction.
        """
        self.db.add(record)
        self.db.flush()

        return record

    def delete(self, record: ModelType) -> None:
        """
        Mark a record for deletion in the current transaction.
        """
        self.db.delete(record)
