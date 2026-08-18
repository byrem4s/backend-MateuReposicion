from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db
from app.api.schemas.intelligence_schema import (
    F8ProductSchema,
    IntelligenceDashboardSchema,
    ProductAlertSchema,
)
from app.api.schemas.pagination_schema import PageSchema
from app.db.models.v2_model import UserV2
from app.services.v2_intelligence_service import (
    get_intelligence_dashboard,
    get_intelligence_items_page,
)


router = APIRouter(prefix="/v2/intelligence", tags=["V2 Intelligence"])


@router.get("/dashboard", response_model=IntelligenceDashboardSchema)
def intelligence_dashboard(
    batch_id: int | None = Query(default=None, ge=1),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return get_intelligence_dashboard(
            db,
            actor=actor,
            batch_id=batch_id,
            lists_limit=5,
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error


@router.get("/alerts/page", response_model=PageSchema[ProductAlertSchema])
def intelligence_alerts_page(
    batch_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=40, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    branch_code: str | None = Query(default=None, max_length=80),
    status: str | None = Query(default=None, max_length=40),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_intelligence_items_page(
        db,
        actor=actor,
        kind="alerts",
        batch_id=batch_id,
        page=page,
        page_size=page_size,
        search=search,
        branch_code=branch_code,
        status=status,
    )


@router.get("/products/page", response_model=PageSchema[F8ProductSchema])
def intelligence_products_page(
    batch_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=40, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    branch_code: str | None = Query(default=None, max_length=80),
    status: str | None = Query(default=None, max_length=40),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_intelligence_items_page(
        db,
        actor=actor,
        kind="products",
        batch_id=batch_id,
        page=page,
        page_size=page_size,
        search=search,
        branch_code=branch_code,
        status=status,
    )
