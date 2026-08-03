# Expone historial de exports operacionales.
from fastapi import APIRouter

from app.api.schemas.export_snapshot_schema import (
    ExportSnapshotSchema
)

from app.db.repositories.export_snapshot_repository import (
    get_export_snapshots
)


router = APIRouter(

    prefix="/exports",

    tags=["Exports"]
)


@router.get(
    "/history"
)

def export_history():

    snapshots = get_export_snapshots()

    return [

        ExportSnapshotSchema(

            analysis_report=snapshot.analysis_report,

            transfer_report=snapshot.transfer_report,

            created_at=snapshot.created_at
        )

        for snapshot in snapshots
    ]