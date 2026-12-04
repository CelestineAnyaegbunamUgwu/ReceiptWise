
from datetime import datetime, timezone

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db


# Initialize the ReceiptWise application.
app = FastAPI(
    title="ReceiptWise API",
    description="Verified Receipt-to-Expense Workflow",
    version="0.1.0"
)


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
        return {
            "status": "unhealthy",
            "database": "disconnected"
        }
