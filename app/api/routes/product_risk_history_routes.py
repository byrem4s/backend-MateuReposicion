from fastapi import APIRouter

from app.api.responses.base_response import (
    ApiResponse
)

from app.api.schemas.error_schema import (
    ErrorSchema
)

from app.api.schemas.product_risk_history_schema import (
    ProductRiskComparisonSchema,
    ProductRiskHistoryPointSchema
)

from app.services.product_risk_history_service import (
    get_latest_product_risk_comparison,
    get_product_risk_history,
    get_product_risk_history_by_branch,
    get_product_risk_history_by_key
)


router = APIRouter(
    prefix="/product-risk-history",
    tags=["Product Risk History"]
)


@router.get("")
def product_risk_history():

    history = get_product_risk_history()

    data = [
        ProductRiskHistoryPointSchema(
            **item
        )
        for item in history
    ]

    return ApiResponse(
        status="SUCCESS",
        data=data
    )


@router.get("/branch/{branch_id}")
def product_risk_history_by_branch(
    branch_id: str
):

    history = get_product_risk_history_by_branch(
        branch_id=branch_id
    )

    data = [
        ProductRiskHistoryPointSchema(
            **item
        )
        for item in history
    ]

    return ApiResponse(
        status="SUCCESS",
        data=data
    )


@router.get("/risk/{risk_key}")
def product_risk_history_by_risk_key(
    risk_key: str
):

    history = get_product_risk_history_by_key(
        risk_key=risk_key
    )

    data = [
        ProductRiskHistoryPointSchema(
            **item
        )
        for item in history
    ]

    return ApiResponse(
        status="SUCCESS",
        data=data
    )


@router.get("/risk/{risk_key}/latest-comparison")
def latest_product_risk_comparison(
    risk_key: str
):

    comparison = get_latest_product_risk_comparison(
        risk_key=risk_key
    )

    if comparison is None:

        return ErrorSchema(
            code="PRODUCT_RISK_HISTORY_NOT_FOUND",
            message="Product risk history not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=ProductRiskComparisonSchema(
            **comparison
        )
    )