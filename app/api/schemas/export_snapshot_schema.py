# Schema de respuesta para historial de exports.
from pydantic import BaseModel

from datetime import datetime


class ExportSnapshotSchema(

    BaseModel
):

    analysis_report: str

    transfer_report: str

    created_at: datetime