
from pydantic import Field

from app.schemas.base import BaseSchema


class ExpenseReviewCreate(BaseSchema):
    """
    Request schema for reviewing a submitted expense.
    """

    comments: str | None = Field(
        default=None,
        max_length=2000
    )
