from fastapi import APIRouter, HTTPException

from app.api.responses.base_response import (
    ApiResponse
)

from app.api.schemas.alert_action_schema import (
    AddAlertRecommendationToF8Schema,
    AlertActionResultSchema,
    AlertRecommendationSchema
)

from app.services.alert_action_service import (
    add_alert_recommendation_to_f8,
    get_alert_recommendation
)


router = APIRouter(
    prefix="/alert-actions",
    tags=["Alert Actions"]
)


@router.get(
    "/recommendation/{risk_key}"
)
def alert_recommendation(
    risk_key: str
):

    recommendation = get_alert_recommendation(
        risk_key
    )

    if recommendation is None:

        raise HTTPException(
            status_code=404,
            detail="Recommendation not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=AlertRecommendationSchema(
            **recommendation
        )
    )


@router.post(
    "/recommendation/{risk_key}/add-to-f8"
)
def add_recommendation_to_f8(
    risk_key: str,
    payload: AddAlertRecommendationToF8Schema
):

    try:

        result = add_alert_recommendation_to_f8(
            risk_key=risk_key,
            payload=payload.model_dump(
                exclude_unset=True
            )
        )

    except ValueError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )

    if result is None:

        raise HTTPException(
            status_code=404,
            detail="Recommendation not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=AlertActionResultSchema(
            **result
        )
    )