from datetime import datetime

from typing import Dict, List, Optional

from pydantic import BaseModel


class KPIHistoryPointSchema(BaseModel):

    execution_id: int
    created_at: datetime
    kpis: Dict[str, float]


class KPIComparisonItemSchema(BaseModel):

    key: str
    label: str

    current: Optional[float] = None
    previous: Optional[float] = None

    difference: Optional[float] = None
    change_percentage: Optional[float] = None

    trend: str
    impact: str


class KPIComparisonSchema(BaseModel):

    current_execution_id: Optional[int] = None
    previous_execution_id: Optional[int] = None

    current_created_at: Optional[datetime] = None
    previous_created_at: Optional[datetime] = None

    kpis: List[KPIComparisonItemSchema]