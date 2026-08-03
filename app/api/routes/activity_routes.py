from typing import Optional

from fastapi import APIRouter

from app.dto.activity_dto import (
    ActivityResponseDTO
)

from app.services.analytics_service import (
    get_activity_data
)


router = APIRouter(
    prefix="/activity",
    tags=["Activity"]
)


@router.get(
    "",
    response_model=ActivityResponseDTO
)
def get_activity(
    execution_id: Optional[int] = None
):

    return get_activity_data(
        execution_id=execution_id
    )


@router.get(
    "/execution/{execution_id}",
    response_model=ActivityResponseDTO
)
def get_activity_by_execution(
    execution_id: int
):

    return get_activity_data(
        execution_id=execution_id
    )