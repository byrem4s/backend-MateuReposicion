from typing import Optional

from fastapi import APIRouter, HTTPException

from app.api.responses.base_response import (
    ApiResponse
)

from app.api.schemas.risk_detail_schema import (
    RiskDetailResponseSchema
)

from app.services.risk_detail_service import (
    get_risk_detail
)


router = APIRouter(
    prefix="/risk-details",
    tags=["Risk Details"]
)


@router.get(
    "/{risk_key}"
)
def risk_detail(
    risk_key: str,
    execution_id: Optional[int] = None
):

    detail = get_risk_detail(
        risk_key=risk_key,
        execution_id=execution_id
    )

    if detail is None:

        raise HTTPException(
            status_code=404,
            detail="Risk detail not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=RiskDetailResponseSchema(
            **detail
        )
    )