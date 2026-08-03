from datetime import datetime

from typing import List, Optional

from pydantic import BaseModel


class HomeUserDTO(BaseModel):

    name: str
    branch: str


class HomeSummaryDTO(BaseModel):

    movements: int
    completed_replenishments: int
    partial_replenishments: int
    without_replenishment: int

    suggested_units: Optional[int] = None
    covered_units: Optional[int] = None
    pending_units: Optional[int] = None
    coverage_rate: Optional[int] = None
    detected_cases: Optional[int] = None
    branches_with_risk: Optional[int] = None
    last_update: Optional[str] = None


class HomeRisksDTO(BaseModel):

    critical: int
    high: int
    medium: int


class HomeRecentActivityDTO(BaseModel):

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

    created_at: datetime
    time: str


class HomeDTO(BaseModel):

    user: HomeUserDTO
    summary: HomeSummaryDTO
    risks: HomeRisksDTO
    recent_activity: List[HomeRecentActivityDTO]