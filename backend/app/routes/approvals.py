
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import (
    ApprovalDecisionCreate,
    ApprovalDecisionResponse,
)
from app.security.dependencies import require_roles
from app.services.approval_service import ApprovalService


router = APIRouter(
    prefix="/approvals",
    tags=["Approvals"],
)


@router.post(
    "/expenses/{expense_id}/decision",
    response_model=ApprovalDecisionResponse,
    status_code=status.HTTP_201_CREATED,
)
def decide_expense(
    expense_id: UUID,
    payload: ApprovalDecisionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("Approver", "Administrator")
    ),
):
    try:
        return ApprovalService(db).decide_expense(
            expense_id=expense_id,
            actor_id=current_user.id,
            decision=payload.decision,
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
