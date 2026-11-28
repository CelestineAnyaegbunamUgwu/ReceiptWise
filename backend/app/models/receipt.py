
import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    String,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Receipt(Base):
    __tablename__ = "receipts"

    __table_args__ = (
        Index("ix_receipts_status_uploaded_at", "status", "uploaded_at"),
        Index("ix_receipts_sha256_hash", "sha256_hash"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    original_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    storage_key: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        unique=True
    )

    content_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    file_size: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False
    )

    sha256_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="uploaded",
        server_default="uploaded"
    )

    duplicate_of_receipt_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("receipts.id"),
        nullable=True,
        index=True
    )

    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    uploader: Mapped["User"] = relationship(
        back_populates="receipts"
    )

    duplicate_of: Mapped["Receipt | None"] = relationship(
        remote_side="Receipt.id",
        foreign_keys=[duplicate_of_receipt_id],
        back_populates="duplicates"
    )

    duplicates: Mapped[list["Receipt"]] = relationship(
        foreign_keys=[duplicate_of_receipt_id],
        back_populates="duplicate_of"
    )

    extraction_runs: Mapped[list["ExtractionRun"]] = relationship(
        back_populates="receipt",
        cascade="all, delete-orphan"
    )

    expense: Mapped["Expense | None"] = relationship(
        back_populates="receipt"
    )
