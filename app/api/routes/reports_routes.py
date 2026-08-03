from typing import Optional

from fastapi.responses import FileResponse

from app.dto.reports_dto import (
    ReportsResponseDTO
)

from app.services.reports_service import (
    get_reports_data,
    get_report_download_file_path
)

from fastapi import APIRouter, HTTPException, Query


router = APIRouter(
    prefix="/reports",
    tags=["Reports"]
)


@router.get(
    "",
    response_model=ReportsResponseDTO
)
def get_reports(
    execution_id: Optional[int] = None,
    report_type: Optional[str] = Query(
        default=None,
        alias="type"
    ),
    status: Optional[str] = None,
    date: Optional[str] = None,
    search: Optional[str] = None
):

    return get_reports_data(
        execution_id=execution_id,
        report_type=report_type,
        status=status,
        date=date,
        search=search
    )


@router.get(
    "/{report_id}/download"
)
def download_report(
    report_id: str
):

    try:

        file_path = get_report_download_file_path(
            report_id
        )

    except PermissionError:

        raise HTTPException(
            status_code=423,
            detail="El archivo está abierto o bloqueado. Cerrá Excel e intentá nuevamente."
        )

    if file_path is None:

        raise HTTPException(
            status_code=404,
            detail="Report not found"
        )

    return FileResponse(
        path=file_path,
        filename=file_path.name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )