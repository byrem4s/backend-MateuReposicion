import io

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db
from app.api.schemas.excel_batch_schema import (
    ExcelBatchAnalysisSchema,
    ExcelBatchCreateSchema,
    ExcelBatchDistributionSchema,
    ExcelBatchSchema,
    ExcelUploadSchema,
    F8ManualOptionsSchema,
    F8ManualOptionsPageSchema,
    F8RecommendationCreateSchema,
    F8RecommendationListSchema,
    F8RecommendationPageSchema,
    F8RecommendationRowSchema,
    F8RecommendationUpdateSchema,
)
from app.api.schemas.pagination_schema import PageSchema, page_payload
from app.core.authorization import UserRole
from app.db.models.v2_model import UserV2
from app.services.excel_batch_service import (
    MAX_FILE_BYTES,
    WorkbookInputError,
    analyze_batch,
    build_result_workbook,
    create_batch,
    delete_draft_batch,
    distribute_batch,
    get_batch_for_actor,
    get_template_workbook,
    import_sales_file,
    import_catalog_file,
    import_stock_file,
    add_f8_recommendation,
    accept_f8,
    list_f8_recommendations,
    list_f8_recommendations_page,
    list_batches_page,
    manual_f8_options,
    manual_f8_options_page,
    remove_f8_recommendation,
    list_batches_for_actor,
    serialize_batch,
    update_f8_recommendation,
)


router = APIRouter(prefix="/v2/excel-batches", tags=["V2 Excel"])


@router.post(
    "",
    response_model=ExcelBatchSchema,
    status_code=status.HTTP_201_CREATED,
)
def add_batch(
    payload: ExcelBatchCreateSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = create_batch(
            db,
            actor=actor,
            **payload.model_dump(),
        )
        return serialize_batch(db, batch)
    except (PermissionError, ValueError) as error:
        _raise_error(error)


@router.get("", response_model=list[ExcelBatchSchema])
def batches(
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return [
            serialize_batch(db, batch)
            for batch in list_batches_for_actor(db, actor=actor)
        ]
    except PermissionError as error:
        _raise_error(error)


@router.get("/page", response_model=PageSchema[ExcelBatchSchema])
def batches_page(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    batch_status: str | None = Query(default=None, alias="status"),
    mode: str | None = Query(default=None),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        rows, total = list_batches_page(
            db, actor=actor, page=page, page_size=page_size,
            search=search, status=batch_status, mode=mode,
        )
        return page_payload(
            [serialize_batch(db, row) for row in rows],
            page=page, page_size=page_size, total=total,
        )
    except PermissionError as error:
        _raise_error(error)


@router.get("/templates/{template_key}")
def download_template(
    template_key: str,
    actor: UserV2 = Depends(get_current_user),
):
    try:
        filename, content = get_template_workbook(
            actor=actor,
            template_key=template_key,
        )
    except (
        LookupError,
        PermissionError,
        RuntimeError,
    ) as error:
        _raise_error(error)
    return StreamingResponse(
        io.BytesIO(content),
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )


@router.get("/{batch_id}", response_model=ExcelBatchSchema)
def batch_detail(
    batch_id: int,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(
            db,
            actor=actor,
            batch_id=batch_id,
        )
        return serialize_batch(db, batch)
    except (LookupError, PermissionError) as error:
        _raise_error(error)


@router.delete("/{batch_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_batch(
    batch_id: int,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(db, actor=actor, batch_id=batch_id)
        delete_draft_batch(db, actor=actor, batch=batch)
    except (LookupError, PermissionError, RuntimeError, ValueError) as error:
        _raise_error(error)


@router.post(
    "/{batch_id}/sales",
    response_model=ExcelUploadSchema,
    status_code=status.HTTP_201_CREATED,
)
async def upload_sales(
    batch_id: int,
    file: UploadFile = File(...),
    branch_code: str | None = Form(default=None),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(
            db,
            actor=actor,
            batch_id=batch_id,
        )
        content = await file.read(MAX_FILE_BYTES + 1)
        upload = import_sales_file(
            db,
            actor=actor,
            batch=batch,
            filename=file.filename or "ventas.xlsx",
            content=content,
            branch_code=branch_code,
        )
        return _find_serialized_upload(db, batch, upload.id)
    except (
        LookupError,
        PermissionError,
        RuntimeError,
        ValueError,
    ) as error:
        _raise_error(error)
    finally:
        await file.close()


@router.post(
    "/{batch_id}/stock",
    response_model=ExcelUploadSchema,
    status_code=status.HTTP_201_CREATED,
)
async def upload_stock(
    batch_id: int,
    file: UploadFile = File(...),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(
            db,
            actor=actor,
            batch_id=batch_id,
        )
        content = await file.read(MAX_FILE_BYTES + 1)
        upload = import_stock_file(
            db,
            actor=actor,
            batch=batch,
            filename=file.filename or "stock.xlsx",
            content=content,
        )
        return _find_serialized_upload(db, batch, upload.id)
    except (
        LookupError,
        PermissionError,
        RuntimeError,
        ValueError,
    ) as error:
        _raise_error(error)
    finally:
        await file.close()


@router.post(
    "/{batch_id}/catalog",
    response_model=ExcelUploadSchema,
    status_code=status.HTTP_201_CREATED,
)
async def upload_catalog(
    batch_id: int,
    file: UploadFile = File(...),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(db, actor=actor, batch_id=batch_id)
        content = await file.read(MAX_FILE_BYTES + 1)
        upload = import_catalog_file(
            db,
            actor=actor,
            batch=batch,
            filename=file.filename or "maestro_productos.xlsx",
            content=content,
        )
        return _find_serialized_upload(db, batch, upload.id)
    except (LookupError, PermissionError, RuntimeError, ValueError) as error:
        _raise_error(error)
    finally:
        await file.close()


@router.post(
    "/{batch_id}/analyze",
    response_model=ExcelBatchAnalysisSchema,
    status_code=status.HTTP_201_CREATED,
)
def run_batch(
    batch_id: int,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(
            db,
            actor=actor,
            batch_id=batch_id,
        )
        result = analyze_batch(db, actor=actor, batch=batch)
        return {
            "batch": serialize_batch(db, batch),
            **result,
        }
    except (
        LookupError,
        PermissionError,
        RuntimeError,
        ValueError,
    ) as error:
        _raise_error(error)


@router.post(
    "/{batch_id}/distribute",
    response_model=ExcelBatchDistributionSchema,
)
def distribute_batch_result(
    batch_id: int,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(
            db,
            actor=actor,
            batch_id=batch_id,
        )
        result = distribute_batch(db, actor=actor, batch=batch)
        return {
            "batch": serialize_batch(db, batch),
            **result,
        }
    except (
        LookupError,
        PermissionError,
        RuntimeError,
        ValueError,
    ) as error:
        _raise_error(error)


@router.post(
    "/{batch_id}/accept",
    response_model=ExcelBatchSchema,
)
def accept_batch_f8(
    batch_id: int,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(
            db,
            actor=actor,
            batch_id=batch_id,
        )
        accepted = accept_f8(db, actor=actor, batch=batch)
        return serialize_batch(db, accepted)
    except (
        LookupError,
        PermissionError,
        RuntimeError,
        ValueError,
    ) as error:
        _raise_error(error)


@router.get(
    "/{batch_id}/recommendations",
    response_model=F8RecommendationListSchema,
)
def f8_recommendations(
    batch_id: int,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(db, actor=actor, batch_id=batch_id)
        return list_f8_recommendations(db, actor=actor, batch=batch)
    except (LookupError, PermissionError, RuntimeError, ValueError) as error:
        _raise_error(error)


@router.get(
    "/{batch_id}/recommendations/page",
    response_model=F8RecommendationPageSchema,
)
def paged_f8_recommendations(
    batch_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=40, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    origin: str | None = Query(default=None, max_length=80),
    destination: str | None = Query(default=None, max_length=80),
    fulfillment_status: str | None = Query(default=None, alias="status"),
    source_type: str | None = Query(default=None),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(db, actor=actor, batch_id=batch_id)
        return list_f8_recommendations_page(
            db, actor=actor, batch=batch, page=page, page_size=page_size,
            search=search, origin=origin, destination=destination,
            fulfillment_status=fulfillment_status, source_type=source_type,
        )
    except (LookupError, PermissionError, RuntimeError, ValueError) as error:
        _raise_error(error)


@router.get(
    "/{batch_id}/recommendations/manual-options",
    response_model=F8ManualOptionsSchema,
)
def f8_manual_options(
    batch_id: int,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(db, actor=actor, batch_id=batch_id)
        return manual_f8_options(db, actor=actor, batch=batch)
    except (LookupError, PermissionError, RuntimeError, ValueError) as error:
        _raise_error(error)


@router.get(
    "/{batch_id}/recommendations/manual-options/page",
    response_model=F8ManualOptionsPageSchema,
)
def paged_f8_manual_options(
    batch_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    origin: str | None = Query(default=None, max_length=80),
    category: str | None = Query(default=None, max_length=120),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(db, actor=actor, batch_id=batch_id)
        return manual_f8_options_page(
            db, actor=actor, batch=batch, page=page, page_size=page_size,
            search=search, origin=origin, category=category,
        )
    except (LookupError, PermissionError, RuntimeError, ValueError) as error:
        _raise_error(error)


@router.post(
    "/{batch_id}/recommendations",
    response_model=F8RecommendationListSchema,
    status_code=status.HTTP_201_CREATED,
)
def create_f8_recommendation(
    batch_id: int,
    payload: F8RecommendationCreateSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(db, actor=actor, batch_id=batch_id)
        return add_f8_recommendation(
            db,
            actor=actor,
            batch=batch,
            origin_code=payload.origin,
            destination_code=payload.destination,
            sku=payload.sku,
            size=payload.size,
            quantity=payload.quantity,
        )
    except (LookupError, PermissionError, RuntimeError, ValueError) as error:
        _raise_error(error)


@router.post(
    "/{batch_id}/recommendations/compact",
    response_model=F8RecommendationRowSchema,
    status_code=status.HTTP_201_CREATED,
)
def create_compact_f8_recommendation(
    batch_id: int,
    payload: F8RecommendationCreateSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(db, actor=actor, batch_id=batch_id)
        return add_f8_recommendation(
            db, actor=actor, batch=batch,
            origin_code=payload.origin, destination_code=payload.destination,
            sku=payload.sku, size=payload.size, quantity=payload.quantity,
            serialize_result=False,
        )
    except (LookupError, PermissionError, RuntimeError, ValueError) as error:
        _raise_error(error)


@router.patch(
    "/{batch_id}/recommendations/{recommendation_id}",
    response_model=F8RecommendationListSchema,
)
def edit_f8_recommendation(
    batch_id: int,
    recommendation_id: int,
    payload: F8RecommendationUpdateSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(db, actor=actor, batch_id=batch_id)
        return update_f8_recommendation(
            db,
            actor=actor,
            batch=batch,
            recommendation_id=recommendation_id,
            quantity=payload.quantity,
        )
    except (LookupError, PermissionError, RuntimeError, ValueError) as error:
        _raise_error(error)


@router.patch(
    "/{batch_id}/recommendations/{recommendation_id}/quantity",
    response_model=F8RecommendationRowSchema,
)
def edit_compact_f8_recommendation(
    batch_id: int,
    recommendation_id: int,
    payload: F8RecommendationUpdateSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(db, actor=actor, batch_id=batch_id)
        return update_f8_recommendation(
            db, actor=actor, batch=batch,
            recommendation_id=recommendation_id, quantity=payload.quantity,
            serialize_result=False,
        )
    except (LookupError, PermissionError, RuntimeError, ValueError) as error:
        _raise_error(error)


@router.delete(
    "/{batch_id}/recommendations/{recommendation_id}",
    response_model=F8RecommendationListSchema,
)
def delete_f8_recommendation(
    batch_id: int,
    recommendation_id: int,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(db, actor=actor, batch_id=batch_id)
        return remove_f8_recommendation(
            db,
            actor=actor,
            batch=batch,
            recommendation_id=recommendation_id,
        )
    except (LookupError, PermissionError, RuntimeError, ValueError) as error:
        _raise_error(error)


@router.delete(
    "/{batch_id}/recommendations/{recommendation_id}/compact",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_compact_f8_recommendation(
    batch_id: int,
    recommendation_id: int,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        batch = get_batch_for_actor(db, actor=actor, batch_id=batch_id)
        remove_f8_recommendation(
            db, actor=actor, batch=batch,
            recommendation_id=recommendation_id,
            serialize_result=False,
        )
    except (LookupError, PermissionError, RuntimeError, ValueError) as error:
        _raise_error(error)


@router.get("/{batch_id}/f8.xlsx")
def download_f8(
    batch_id: int,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        if actor.role not in {
            UserRole.SYSTEM_OWNER.value,
            UserRole.COMPANY_ADMIN.value,
        }:
            raise PermissionError(
                "Solo el administrador o un jefe de empresa pueden descargar el F8"
            )
        batch = get_batch_for_actor(
            db,
            actor=actor,
            batch_id=batch_id,
        )
        content = build_result_workbook(db, batch)
    except (
        LookupError,
        PermissionError,
        RuntimeError,
        ValueError,
    ) as error:
        _raise_error(error)
    filename = (
        f"F8_{batch.period_from.isoformat()}_"
        f"{batch.period_to.isoformat()}.xlsx"
    )
    return StreamingResponse(
        io.BytesIO(content),
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )


def _find_serialized_upload(db: Session, batch, upload_id: int) -> dict:
    serialized = serialize_batch(db, batch)
    return next(
        item
        for item in serialized["uploads"]
        if item["id"] == upload_id
    )


def _raise_error(error: Exception):
    if isinstance(error, WorkbookInputError):
        raise HTTPException(
            status_code=422,
            detail={
                "message": str(error),
                "errors": error.errors,
            },
        ) from error
    if isinstance(error, PermissionError):
        status_code = 403
    elif isinstance(error, LookupError):
        status_code = 404
    elif isinstance(error, RuntimeError):
        status_code = 409
    else:
        status_code = 422
    raise HTTPException(status_code=status_code, detail=str(error)) from error
