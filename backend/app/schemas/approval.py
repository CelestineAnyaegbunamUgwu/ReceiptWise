
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.base import BaseSchema


class ApprovalDecisionCreate(BaseSchema):
    """
    Request schema for approving or rejecting an expense.
    """

    decision: Literal["approved", "rejected"]

    comments: str | None = Field(
        default=None,
        max_length=2000
    )


class ApprovalDecisionResponse(BaseSchema):
    """
    Response schema for an expense approval decision.
    """

    id: UUID
    expense_id: UUID
    decided_by: UUID
    decision: str
    comments: str | None
    decided_at: datetime
