from fastapi import APIRouter, HTTPException

from app.api.responses.base_response import (
    ApiResponse
)

from app.api.schemas.f8_draft_schema import (
    F8DraftRowCreateSchema,
    F8DraftRowUpdateSchema,
    F8DraftSchema
)

from app.services.f8_draft_service import (
    add_row_to_draft,
    confirm_draft,
    delete_row_from_draft,
    get_draft_by_execution_id,
    get_draft_by_id,
    get_latest_draft,
    list_f8_drafts,
    update_row_in_draft
)

from app.services.f8_validation_service import (
    get_f8_draft_validation,
    get_f8_row_options
)

router = APIRouter(
    prefix="/f8-drafts",
    tags=["F8 Drafts"]
)


@router.get("")
def get_f8_drafts():

    drafts = list_f8_drafts()

    data = [
        F8DraftSchema(
            **draft
        )
        for draft in drafts
    ]

    return ApiResponse(
        status="SUCCESS",
        data=data
    )


@router.get("/latest")
def latest_f8_draft():

    draft = get_latest_draft()

    if draft is None:
        raise HTTPException(
            status_code=404,
            detail="F8 draft not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=F8DraftSchema(
            **draft
        )
    )


@router.get("/execution/{execution_id}")
def f8_draft_by_execution(
    execution_id: int
):

    draft = get_draft_by_execution_id(
        execution_id
    )

    if draft is None:
        raise HTTPException(
            status_code=404,
            detail="F8 draft not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=F8DraftSchema(
            **draft
        )
    )


@router.get("/{draft_id}")
def f8_draft_detail(
    draft_id: int
):

    draft = get_draft_by_id(
        draft_id
    )

    if draft is None:
        raise HTTPException(
            status_code=404,
            detail="F8 draft not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=F8DraftSchema(
            **draft
        )
    )


@router.post("/{draft_id}/rows")
def add_f8_row(
    draft_id: int,
    payload: F8DraftRowCreateSchema
):

    try:

        draft = add_row_to_draft(
            draft_id=draft_id,
            data=payload.model_dump()
        )

    except ValueError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )

    if draft is None:
        raise HTTPException(
            status_code=404,
            detail="F8 draft not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=F8DraftSchema(
            **draft
        )
    )


@router.put("/{draft_id}/rows/{row_id}")
def update_f8_row(
    draft_id: int,
    row_id: int,
    payload: F8DraftRowUpdateSchema
):

    try:

        draft = update_row_in_draft(
            draft_id=draft_id,
            row_id=row_id,
            data=payload.model_dump(
                exclude_unset=True
            )
        )

    except ValueError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )

    if draft is None:
        raise HTTPException(
            status_code=404,
            detail="F8 draft or row not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=F8DraftSchema(
            **draft
        )
    )


@router.delete("/{draft_id}/rows/{row_id}")
def delete_f8_row(
    draft_id: int,
    row_id: int
):

    try:

        draft = delete_row_from_draft(
            draft_id=draft_id,
            row_id=row_id
        )

    except ValueError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )

    if draft is None:
        raise HTTPException(
            status_code=404,
            detail="F8 draft or row not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=F8DraftSchema(
            **draft
        )
    )

@router.get("/{draft_id}/validation")
def validate_f8_draft(
    draft_id: int
):

    validation = get_f8_draft_validation(
        draft_id
    )

    if validation is None:

        raise HTTPException(
            status_code=404,
            detail="F8 draft not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=validation
    )


@router.get("/{draft_id}/rows/{row_id}/options")
def f8_row_options(
    draft_id: int,
    row_id: int
):

    options = get_f8_row_options(
        draft_id=draft_id,
        row_id=row_id
    )

    if options is None:

        raise HTTPException(
            status_code=404,
            detail="F8 draft or row not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=options
    )

@router.post("/{draft_id}/confirm")
def confirm_f8(
    draft_id: int
):

    try:

        draft = confirm_draft(
            draft_id
        )

    except ValueError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )

    if draft is None:
        raise HTTPException(
            status_code=404,
            detail="F8 draft not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=F8DraftSchema(
            **draft
        )
    )