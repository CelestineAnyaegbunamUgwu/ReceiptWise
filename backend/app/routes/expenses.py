
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import ExpenseCreate, ExpenseResponse
from app.security.dependencies import get_current_user
from app.services import ExpenseService, ExpenseWorkflowService
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status


router = APIRouter(
    prefix="/expenses",
    tags=["Expenses"],
)


@router.post(
    "",
    response_model=ExpenseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_expense(
    expense_data: ExpenseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Create a draft expense for the authenticated user.
    """

    service = ExpenseService(db)

    try:
        expense = service.create_expense(
            receipt_id=expense_data.receipt_id,
            submitted_by=current_user.id,
            category=expense_data.category,
            total_amount=expense_data.total_amount,
            currency=expense_data.currency,
            merchant_name=expense_data.merchant_name,
            description=expense_data.description,
            expense_date=expense_data.expense_date,
            subtotal=expense_data.subtotal,
            tax_amount=expense_data.tax_amount,
        )

        return expense

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

@router.get(
    "/{expense_id}",
    response_model=ExpenseResponse,
    status_code=status.HTTP_200_OK,
)

def get_expense(
    expense_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Retrieve an expense belonging to the authenticated user.
    """

    service = ExpenseService(db)
    expense = service.get_expense(expense_id)

    if expense is None or expense.submitted_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expense not found.",
        )

    return expense

@router.get(
    "",
    response_model=list[ExpenseResponse],
    status_code=status.HTTP_200_OK,
)
def list_expenses(
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Retrieve expenses belonging to the authenticated user.
    """

    service = ExpenseService(db)

    expenses = service.get_by_submitter(
        submitted_by=current_user.id,
        limit=limit,
        offset=offset,
    )

    return expenses

@router.post(
    "/{expense_id}/submit",
    response_model=ExpenseResponse,
    status_code=status.HTTP_200_OK,
)
def submit_expense(
    expense_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Submit the authenticated user's draft expense for review.
    """

    service = ExpenseWorkflowService(db)

    try:
        expense = service.submit_expense(
            expense_id=expense_id,
            actor_id=current_user.id,
        )

        return expense

    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        error_status = (
            status.HTTP_404_NOT_FOUND
            if str(exc) == "Expense not found."
            else status.HTTP_400_BAD_REQUEST
        )

        raise HTTPException(
            status_code=error_status,
            detail=str(exc),
        ) from exc
