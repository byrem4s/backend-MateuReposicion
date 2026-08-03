from typing import Optional

from fastapi import APIRouter, HTTPException

from app.dto.branches_dto import (
    BranchDetailDTO,
    BranchesResponseDTO
)

from app.services.analytics_service import (
    get_branch_detail_data,
    get_branches_data
)


router = APIRouter(
    prefix="/branches",
    tags=["Branches"]
)


@router.get(
    "",
    response_model=BranchesResponseDTO
)
def branches(
    execution_id: Optional[int] = None
):

    data = get_branches_data(
        execution_id=execution_id
    )

    if data is None:

        raise HTTPException(
            status_code=404,
            detail="Branches data not found for selected execution"
        )

    return data


@router.get(
    "/{branch_id}",
    response_model=BranchDetailDTO
)
def branch_detail(
    branch_id: str,
    execution_id: Optional[int] = None
):

    data = get_branch_detail_data(
        branch_id=branch_id,
        execution_id=execution_id
    )

    if data is None:

        raise HTTPException(
            status_code=404,
            detail="Branch detail not found for selected execution"
        )

    return data