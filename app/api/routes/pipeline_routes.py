from fastapi import APIRouter, HTTPException

from app.orchestrator.dataset_discovery import (
    discover_pipeline_datasets
)

from app.orchestrator.execution_guard import (
    validate_pipeline_execution
)

from app.orchestrator.pipeline_runner import (
    run_operational_pipeline
)

from app.api.responses.base_response import (
    ApiResponse
)

from app.api.schemas.pipeline_schema import (
    PipelineStatusSchema
)

from app.api.schemas.pipeline_execution_schema import (
    PipelineExecutionSchema
)

from app.core.exceptions import (
    PipelineException
)

from app.db.repositories.execution_repository import (
    get_execution_logs,
    get_execution_log_by_id
)

from app.api.schemas.execution_log_schema import (
    ExecutionLogSchema
)


router = APIRouter(
    prefix="/pipeline",
    tags=["Pipeline"]
)


@router.get(
    "/status"
)
def pipeline_status():

    datasets = discover_pipeline_datasets()

    try:

        validate_pipeline_execution()

        data = PipelineStatusSchema(
            pipeline_ready=True,
            stock_available=datasets["stock"],
            deposito_available=datasets["deposito"],
            sales_available=datasets["sales_ready"],
            fresh_sales_files=len(
                datasets["fresh_sales_files"]
            ),
            total_sales_files=len(
                datasets["sales_files"]
            )
        )

        return ApiResponse(
            status="SUCCESS",
            data=data
        )

    except PipelineException as error:

        raise HTTPException(
            status_code=409,
            detail=error.message,
            headers={"X-Error-Code": error.code},
        )


@router.post(
    "/run"
)
def run_pipeline():

    try:

        result = run_operational_pipeline()

        data = PipelineExecutionSchema(
            executed=result["executed"],
            message=result["message"]
        )

        return ApiResponse(
            status="SUCCESS",
            data=data
        )

    except PipelineException as error:

        raise HTTPException(
            status_code=422,
            detail=error.message,
            headers={"X-Error-Code": error.code},
        )


@router.get(
    "/history"
)
def pipeline_history():

    logs = get_execution_logs()

    data = [
        build_execution_log_schema(
            log
        )
        for log in logs
    ]

    return ApiResponse(
        status="SUCCESS",
        data=data
    )


@router.get(
    "/history/{execution_id}"
)
def pipeline_history_detail(
    execution_id: int
):

    log = get_execution_log_by_id(
        execution_id
    )

    if log is None:

        raise HTTPException(
            status_code=404,
            detail="Execution not found",
            headers={"X-Error-Code": "EXECUTION_NOT_FOUND"},
        )

    return ApiResponse(
        status="SUCCESS",
        data=build_execution_log_schema(
            log
        )
    )


def build_execution_log_schema(
    log
):

    return ExecutionLogSchema(
        id=log.id,
        status=log.status,
        message=log.message,
        error_code=log.error_code,
        analysis_report=log.analysis_report,
        transfer_report=log.transfer_report,
        started_at=log.started_at,
        finished_at=log.finished_at,
        duration_seconds=log.duration_seconds,
        created_at=log.created_at,
        updated_at=log.updated_at
    )
