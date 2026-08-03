from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db
from app.api.schemas.intelligence_schema import IntelligenceDashboardSchema
from app.db.models.v2_model import UserV2
from app.services.v2_intelligence_service import get_intelligence_dashboard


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
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error

