
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class FieldCorrection(Base):
    __tablename__ = "field_corrections"

    __table_args__ = (
        Index(
            "ix_field_corrections_field_corrected_at",
            "extracted_field_id",
            "corrected_at"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    extracted_field_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("extracted_fields.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    corrected_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    original_value: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    corrected_value: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    correction_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    corrected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    extracted_field: Mapped["ExtractedField"] = relationship(
        back_populates="corrections"
    )

    corrected_by_user: Mapped["User"] = relationship(
        back_populates="field_corrections"
    )
