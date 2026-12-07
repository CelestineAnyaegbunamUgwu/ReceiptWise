
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas import ReceiptResponse
from app.security.dependencies import get_current_user
from app.services import ReceiptService
from app.storage.file_storage import FileStorageService


router = APIRouter(prefix="/receipts", tags=["Receipts"])


def remove_stored_file(storage_key: str | None) -> None:
    """
    Remove a stored file if receipt database creation fails.
    """

    if not storage_key:
        return

    file_path = Path(settings.UPLOAD_DIRECTORY) / storage_key

    try:
        file_path.unlink(missing_ok=True)
    except OSError:
        pass


@router.post(
    "/upload",
    response_model=ReceiptResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_receipt(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Upload a receipt belonging to the authenticated user.
    """

    original_filename = (
        (file.filename or "")
        .replace("\\", "/")
        .rsplit("/", 1)[-1]
        .strip()
    )

    if not original_filename or "\x00" in original_filename:
        await file.close()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid filename is required.",
        )

    if len(original_filename) > 255:
        await file.close()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename cannot exceed 255 characters.",
        )

    storage_key = None

    try:
        (
            storage_key,
            content_type,
            file_size,
            sha256_hash,
        ) = await FileStorageService().save_upload(file)

        receipt = ReceiptService(db).create_receipt(
            uploaded_by=current_user.id,
            original_filename=original_filename,
            storage_key=storage_key,
            content_type=content_type,
            file_size=file_size,
            sha256_hash=sha256_hash,
        )

        return receipt

    except ValueError as exc:
        remove_stored_file(storage_key)

        message = str(exc)

        if "exceeds the 10 MB limit" in message:
            response_status = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
        elif "Unsupported" in message or "Only JPEG" in message:
            response_status = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
        else:
            response_status = status.HTTP_400_BAD_REQUEST

        raise HTTPException(
            status_code=response_status,
            detail=message,
        ) from exc

    except Exception:
        remove_stored_file(storage_key)
        raise
