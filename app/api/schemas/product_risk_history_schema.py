from datetime import datetime

from typing import List, Optional

from pydantic import BaseModel


class ProductRiskHistoryPointSchema(BaseModel):

    execution_id: int
    created_at: datetime

    risk_key: str

    branch_id: Optional[str] = None
    branch: str

    product_code: str
    size: str

    priority: str
    risk_type: str

    sold: int = 0
    stock: int = 0
    needed: int = 0
    residual_need: int = 0

    average_velocity: float = 0
    coverage_days: Optional[float] = None

    reason: Optional[str] = None


class ProductRiskComparisonSchema(BaseModel):

    risk_key: str

    branch_id: Optional[str] = None
    branch: str

    product_code: str
    size: str

    current_execution_id: Optional[int] = None
    previous_execution_id: Optional[int] = None

    current_priority: Optional[str] = None
    previous_priority: Optional[str] = None

    current_needed: Optional[int] = None
    previous_needed: Optional[int] = None

    current_stock: Optional[int] = None
    previous_stock: Optional[int] = None

    current_residual_need: Optional[int] = None
    previous_residual_need: Optional[int] = None

    trend: str
    impact: str