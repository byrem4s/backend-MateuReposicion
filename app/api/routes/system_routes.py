# Expone el estado operacional del backend.
from fastapi import APIRouter

from app.orchestrator.system_health import (
    get_system_health
)

from app.orchestrator.warning_engine import (
    get_operational_warnings
)


router = APIRouter(

    prefix="/system",

    tags=["System"]
)


@router.get(
    "/health"
)

def system_health():

    return get_system_health()


@router.get(
    "/warnings"
)

def system_warnings():

    return get_operational_warnings()