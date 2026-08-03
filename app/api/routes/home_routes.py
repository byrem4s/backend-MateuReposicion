from typing import Optional

from fastapi import APIRouter, HTTPException

from app.dto.home_dto import (
    HomeDTO
)

from app.services.analytics_service import (
    get_home_data
)


router = APIRouter(
    prefix="/home",
    tags=["Home"]
)


@router.get(
    "",
    response_model=HomeDTO
)
def home(
    execution_id: Optional[int] = None
):

    data = get_home_data(
        execution_id=execution_id
    )

    if data is None:

        raise HTTPException(
            status_code=404,
            detail="Home data not found for selected execution"
        )

    return data