
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Expense, User
from app.schemas import ExpenseResponse, ExpenseReviewCreate
from app.security.dependencies import require_roles
from app.services import ReviewService


router = APIRouter(
    prefix="/reviews",
    tags=["Expense Reviews"],
)


@router.get(
    "/queue",
    response_model=list[ExpenseResponse],
)
def get_review_queue(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("Reviewer", "Administrator")
    ),
):
    statement = (
        select(Expense)
        .where(Expense.status == "submitted")
        .order_by(Expense.created_at.asc())
        .limit(limit)
        .offset(offset)
    )

    return db.scalars(statement).all()


@router.post(
    "/expenses/{expense_id}",
    response_model=ExpenseResponse,
    status_code=status.HTTP_200_OK,
)
def review_expense(
    expense_id: UUID,
    payload: ExpenseReviewCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("Reviewer", "Administrator")
    ),
):
    try:
        return ReviewService(db).review_expense(
            expense_id=expense_id,
            actor_id=current_user.id,
            comments=payload.comments,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )
