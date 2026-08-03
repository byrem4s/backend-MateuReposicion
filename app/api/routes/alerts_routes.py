from typing import Optional

from fastapi import APIRouter, HTTPException

from app.dto.alerts_dto import (
    AlertsResponseDTO
)

from app.services.analytics_service import (
    get_alerts_data
)


router = APIRouter(
    prefix="/alerts",
    tags=["Alerts"]
)


@router.get(
    "",
    response_model=AlertsResponseDTO
)
def alerts(
    execution_id: Optional[int] = None
):

    data = get_alerts_data(
        execution_id=execution_id
    )

    if data is None:

        raise HTTPException(
            status_code=404,
            detail="Alerts data not found for selected execution"
        )

    return data