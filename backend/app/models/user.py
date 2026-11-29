
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from app.models.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )

    full_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    user_roles: Mapped[list["UserRole"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan"
    )

    receipts: Mapped[list["Receipt"]] = relationship(
        back_populates="uploader"
    )


    field_corrections: Mapped[list["FieldCorrection"]] = relationship(
        back_populates="corrected_by_user"
    )

    submitted_expenses: Mapped[list["Expense"]] = relationship(
        back_populates="submitter"
    )
    approval_decisions: Mapped[list["ApprovalDecision"]] = relationship(
        back_populates="decided_by_user"
    )
    audit_events: Mapped[list["AuditEvent"]] = relationship(
        back_populates="actor"
    )
