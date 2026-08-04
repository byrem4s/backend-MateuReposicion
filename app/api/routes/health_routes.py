from fastapi import APIRouter, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db.database import SessionLocal

router = APIRouter(
    prefix="/health",
    tags=["Health"]
)


@router.get("/")
def health_check():
    return {
        "status": "ok",
        "service": "mateu-replenishment-api",
    }


@router.get("/ready")
def readiness_check(response: Response):
    """Confirma que la API puede atender tráfico y consultar PostgreSQL."""
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {
            "status": "unavailable",
            "database": "unavailable",
        }
    finally:
        db.close()
    return {
        "status": "ready",
        "database": "ok",
    }
