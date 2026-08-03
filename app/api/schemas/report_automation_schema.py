from datetime import datetime

from typing import List, Optional

from pydantic import BaseModel


class ReportAutomationConfigSchema(BaseModel):

    id: int
    enabled: bool
    frequency: str
    hour: int
    minute: int
    weekday: Optional[int] = None

    last_run_at: Optional[datetime] = None
    next_run_at: Optional[datetime] = None

    schedule_label: str

    created_at: datetime
    updated_at: datetime


class ReportAutomationConfigUpdateSchema(BaseModel):

    enabled: Optional[bool] = None
    frequency: Optional[str] = None
    hour: Optional[int] = None
    minute: Optional[int] = None
    weekday: Optional[int] = None


class ReportAutomationRunSchema(BaseModel):

    id: int
    execution_id: Optional[int] = None

    status: str
    message: Optional[str] = None

    started_at: datetime
    finished_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None

    created_at: datetime


class ReportAutomationRunsResponseSchema(BaseModel):

    runs: List[ReportAutomationRunSchema]


class ReportAutomationRunNowResponseSchema(BaseModel):

    run: ReportAutomationRunSchema