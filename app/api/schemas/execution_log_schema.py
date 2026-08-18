from datetime import datetime

from typing import Optional

from pydantic import BaseModel, ConfigDict


class ExecutionLogSchema(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int

    status: str

    message: Optional[str] = None

    error_code: Optional[str] = None

    analysis_report: Optional[str] = None

    transfer_report: Optional[str] = None

    started_at: datetime

    finished_at: Optional[datetime] = None

    duration_seconds: Optional[int] = None

    created_at: datetime

    updated_at: datetime
