from datetime import datetime

from typing import List, Optional

from pydantic import BaseModel


class BranchHealthPointSchema(BaseModel):

    execution_id: int
    created_at: datetime

    branch_id: str
    branch: str

    health: float
    risk_level: str

    break_risk: int = 0
    no_rotation: int = 0
    overstock: int = 0
    incomplete_curve: int = 0

    total_cases: int = 0


class BranchHealthComparisonSchema(BaseModel):

    branch_id: str
    branch: str

    current_execution_id: Optional[int] = None
    previous_execution_id: Optional[int] = None

    current_health: Optional[float] = None
    previous_health: Optional[float] = None

    difference: Optional[float] = None
    trend: str
    impact: str