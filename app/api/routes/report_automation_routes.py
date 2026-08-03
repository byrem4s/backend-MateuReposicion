from fastapi import APIRouter, HTTPException, Query

from app.api.responses.base_response import (
    ApiResponse
)

from app.api.schemas.report_automation_schema import (
    ReportAutomationConfigSchema,
    ReportAutomationConfigUpdateSchema,
    ReportAutomationRunNowResponseSchema,
    ReportAutomationRunsResponseSchema
)

from app.services.report_automation_service import (
    get_report_automation_config,
    get_report_automation_history,
    run_report_automation_now,
    update_report_automation_settings
)


router = APIRouter(
    prefix="/report-automation",
    tags=["Report Automation"]
)


@router.get(
    "/config"
)
def report_automation_config():

    data = get_report_automation_config()

    return ApiResponse(
        status="SUCCESS",
        data=ReportAutomationConfigSchema(
            **data
        )
    )


@router.put(
    "/config"
)
def update_report_automation_config(
    payload: ReportAutomationConfigUpdateSchema
):

    try:

        data = update_report_automation_settings(
            payload.model_dump(
                exclude_unset=True
            )
        )

    except ValueError as error:

        raise HTTPException(
            status_code=409,
            detail=str(
                error
            )
        )

    return ApiResponse(
        status="SUCCESS",
        data=ReportAutomationConfigSchema(
            **data
        )
    )


@router.post(
    "/run-now"
)
def report_automation_run_now():

    data = run_report_automation_now()

    return ApiResponse(
        status="SUCCESS",
        data=ReportAutomationRunNowResponseSchema(
            **data
        )
    )


@router.get(
    "/runs"
)
def report_automation_runs(
    limit: int = Query(
        default=50,
        ge=1,
        le=200
    )
):

    data = get_report_automation_history(
        limit=limit
    )

    return ApiResponse(
        status="SUCCESS",
        data=ReportAutomationRunsResponseSchema(
            **data
        )
    )