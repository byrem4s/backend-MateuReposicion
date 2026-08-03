import os
from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter,
    HTTPException,
    UploadFile,
    File,
    status,
)

from app.core.paths import (
    CURRENT_BATCH_SALES_DIR
)


router = APIRouter(
    prefix="/uploads",
    tags=["Uploads"]
)

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
CHUNK_BYTES = 1024 * 1024


@router.post("/sales")
async def upload_sales_file(
    file: UploadFile = File(...)
):

    CURRENT_BATCH_SALES_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    original_name = (file.filename or "").strip()
    safe_name = Path(
        original_name.replace("\\", "/")
    ).name

    if (
        not safe_name
        or safe_name != original_name.replace("\\", "/")
        or Path(safe_name).suffix.lower() != ".xlsx"
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Solo se aceptan archivos .xlsx con un nombre seguro",
        )

    stored_name = f"{uuid4().hex}_{safe_name}"
    file_path = (
        CURRENT_BATCH_SALES_DIR / stored_name
    ).resolve()
    upload_root = CURRENT_BATCH_SALES_DIR.resolve()

    if file_path.parent != upload_root:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Nombre de archivo inválido",
        )

    temporary_path = file_path.with_suffix(".part")
    total_bytes = 0

    try:
        with open(temporary_path, "wb") as buffer:
            while chunk := await file.read(CHUNK_BYTES):
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="El archivo supera el límite de 25 MB",
                    )
                buffer.write(chunk)
        os.replace(temporary_path, file_path)
    finally:
        await file.close()
        if temporary_path.exists():
            temporary_path.unlink()

    return {
        "success": True,
        "filename": safe_name,
        "stored_filename": stored_name,
        "size_bytes": total_bytes,
    }


@router.get("/sales/current-batch")
def get_current_batch_files():

    files = sorted(
        CURRENT_BATCH_SALES_DIR.glob("*.xlsx")
    )

    return {
        "count": len(files),
        "files": [
            file.name
            for file in files
        ]
    }


@router.delete("/sales/current-batch")
def clear_current_batch():

    for file in CURRENT_BATCH_SALES_DIR.glob("*.xlsx"):

        file.unlink()

    return {
        "success": True,
        "message": "Current batch cleared"
    }
