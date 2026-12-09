
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.routes.auth import router as auth_router
from app.routes.receipts import router as receipts_router
from app.routes.expenses import router as expenses_router
from app.routes.approvals import router as approvals_router
from app.routes.reviews import router as reviews_router


# Initialize the ReceiptWise application.
app = FastAPI(
    title="ReceiptWise API",
    description="Verified Receipt-to-Expense Workflow",
    version="0.1.0"
)


# Register application routers.
app.include_router(auth_router)
app.include_router(receipts_router)
app.include_router(expenses_router)
app.include_router(approvals_router)
app.include_router(reviews_router)


@app.get("/")
def home():
    return {
        "message": "Welcome to ReceiptWise API",
        "application": "ReceiptWise",
        "version": "0.1.0",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "ReceiptWise",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@app.get("/health/database")
def database_health_check(
    db: Session = Depends(get_db)
):
    try:
        db.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected"
        }

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "unhealthy",
                "database": "disconnected"
            }
        )
