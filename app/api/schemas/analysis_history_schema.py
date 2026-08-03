from datetime import datetime

from typing import List, Optional

from pydantic import BaseModel


class AnalysisHistoryReportSchema(BaseModel):

    analysis_report: Optional[str] = None
    transfer_report: Optional[str] = None

    analysis_file_name: Optional[str] = None
    transfer_file_name: Optional[str] = None


class AnalysisHistoryItemSchema(BaseModel):

    execution_id: int

    status: str
    message: Optional[str] = None

    created_at: datetime
    finished_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None

    date: str
    time: str

    movements: int = 0
    detected_cases: int = 0
    branches_with_risk: int = 0
    coverage_rate: Optional[int] = None

    critical: int = 0
    high: int = 0
    medium: int = 0

    reports: Optional[AnalysisHistoryReportSchema] = None


class AnalysisHistoryDaySchema(BaseModel):

    date: str
    total: int
    completed: int
    failed: int

    analyses: List[AnalysisHistoryItemSchema]


class AnalysisHistorySummarySchema(BaseModel):

    total: int
    completed: int
    failed: int
    days: int


class AnalysisHistoryResponseSchema(BaseModel):

    summary: AnalysisHistorySummarySchema
    days: List[AnalysisHistoryDaySchema]