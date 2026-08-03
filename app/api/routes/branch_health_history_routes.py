from fastapi import APIRouter

from app.api.responses.base_response import (
    ApiResponse
)

from app.api.schemas.error_schema import (
    ErrorSchema
)

from app.api.schemas.branch_health_history_schema import (
    BranchHealthComparisonSchema,
    BranchHealthPointSchema
)

from app.services.branch_health_history_service import (
    get_all_branch_health_history,
    get_branch_health_history,
    get_latest_branch_health_comparison
)


router = APIRouter(
    prefix="/branch-health-history",
    tags=["Branch Health History"]
)


@router.get("")
def branch_health_history():

    history = get_all_branch_health_history()

    data = [
        BranchHealthPointSchema(
            **item
        )
        for item in history
    ]

    return ApiResponse(
        status="SUCCESS",
        data=data
    )


@router.get("/{branch_id}")
def branch_health_history_by_branch(
    branch_id: str
):

    history = get_branch_health_history(
        branch_id=branch_id
    )

    data = [
        BranchHealthPointSchema(
            **item
        )
        for item in history
    ]

    return ApiResponse(
        status="SUCCESS",
        data=data
    )


@router.get("/{branch_id}/latest-comparison")
def branch_health_latest_comparison(
    branch_id: str
):

    comparison = get_latest_branch_health_comparison(
        branch_id=branch_id
    )

    if comparison is None:

        return ErrorSchema(
            code="BRANCH_HEALTH_NOT_FOUND",
            message="Branch health history not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=BranchHealthComparisonSchema(
            **comparison
        )
    )