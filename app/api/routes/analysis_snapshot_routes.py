from fastapi import APIRouter

from app.api.responses.base_response import (
    ApiResponse
)

from app.api.schemas.error_schema import (
    ErrorSchema
)

from app.api.schemas.analysis_snapshot_schema import (
    AnalysisSnapshotSchema
)

from app.db.repositories.analysis_snapshot_repository import (
    get_analysis_snapshot_by_execution_id,
    get_latest_analysis_snapshot,
    get_analysis_snapshots
)


router = APIRouter(
    prefix="/analysis-snapshots",
    tags=["Analysis Snapshots"]
)


@router.get("")
def list_analysis_snapshots():

    snapshots = get_analysis_snapshots()

    data = [
        AnalysisSnapshotSchema.model_validate(
            snapshot
        )
        for snapshot in snapshots
    ]

    return ApiResponse(
        status="SUCCESS",
        data=data
    )


@router.get("/latest")
def latest_analysis_snapshot():

    snapshot = get_latest_analysis_snapshot()

    if snapshot is None:

        return ErrorSchema(
            code="ANALYSIS_SNAPSHOT_NOT_FOUND",
            message="No analysis snapshot found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=AnalysisSnapshotSchema.model_validate(
            snapshot
        )
    )


@router.get("/{execution_id}")
def analysis_snapshot_detail(
    execution_id: int
):

    snapshot = get_analysis_snapshot_by_execution_id(
        execution_id
    )

    if snapshot is None:

        return ErrorSchema(
            code="ANALYSIS_SNAPSHOT_NOT_FOUND",
            message="Analysis snapshot not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=AnalysisSnapshotSchema.model_validate(
            snapshot
        )
    )