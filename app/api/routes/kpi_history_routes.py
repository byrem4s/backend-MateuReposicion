from fastapi import APIRouter

from app.api.responses.base_response import (
    ApiResponse
)

from app.api.schemas.kpi_history_schema import (
    KPIComparisonSchema,
    KPIHistoryPointSchema
)

from app.services.kpi_history_service import (
    get_kpi_history,
    get_latest_kpi_comparison
)


router = APIRouter(
    prefix="/kpi-history",
    tags=["KPI History"]
)


@router.get("")
def kpi_history():

    history = get_kpi_history()

    data = [
        KPIHistoryPointSchema(
            execution_id=item["execution_id"],
            created_at=item["created_at"],
            kpis=item["kpis"]
        )
        for item in history
    ]

    return ApiResponse(
        status="SUCCESS",
        data=data
    )


@router.get("/latest-comparison")
def latest_kpi_comparison():

    comparison = get_latest_kpi_comparison()

    data = KPIComparisonSchema(
        current_execution_id=comparison["current_execution_id"],
        previous_execution_id=comparison["previous_execution_id"],
        current_created_at=comparison["current_created_at"],
        previous_created_at=comparison["previous_created_at"],
        kpis=comparison["kpis"]
    )

    return ApiResponse(
        status="SUCCESS",
        data=data
    )