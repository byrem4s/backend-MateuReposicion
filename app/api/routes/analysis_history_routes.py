from typing import Optional

from fastapi import APIRouter, Query

from app.api.responses.base_response import (
    ApiResponse
)

from app.api.schemas.analysis_history_schema import (
    AnalysisHistoryResponseSchema
)

from app.services.analysis_history_service import (
    get_analysis_history
)


router = APIRouter(
    prefix="/analysis-history",
    tags=["Analysis History"]
)


@router.get("")
def analysis_history(
    limit: int = Query(
        default=50,
        ge=1,
        le=200
    ),
    date: Optional[str] = None
):

    data = get_analysis_history(
        limit=limit,
        date=date
    )

    return ApiResponse(
        status="SUCCESS",
        data=AnalysisHistoryResponseSchema(
            **data
        )
    )