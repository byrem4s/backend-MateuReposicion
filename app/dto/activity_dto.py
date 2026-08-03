from datetime import datetime

from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class ActivitySummaryDTO(BaseModel):

    total: int
    completed: int
    failed: int
    warnings: int

    pipeline_events: int
    f8_events: int
    report_events: int


class ActivityItemDTO(BaseModel):

    id: str

    event_type: str
    status: str
    severity: str
    source: str

    title: str
    description: str

    execution_id: Optional[int] = None
    draft_id: Optional[int] = None
    row_id: Optional[int] = None

    details: Dict[str, Any] = {}

    created_at: datetime
    time: str


class ActivityResponseDTO(BaseModel):

    summary: ActivitySummaryDTO
    activities: List[ActivityItemDTO]