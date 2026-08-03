from datetime import datetime

from typing import List, Optional

from pydantic import BaseModel


class RiskDetailCurrentSchema(BaseModel):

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


class RiskDetailHistoryPointSchema(BaseModel):

    execution_id: int
    created_at: datetime

    priority: str
    sold: int
    stock: int
    needed: int
    residual_need: int
    average_velocity: float = 0
    coverage_days: Optional[float] = None


class RiskDetailComparisonSchema(BaseModel):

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


class RiskDetailRecommendationSchema(BaseModel):

    title: str
    reason: str
    confidence: str

    suggested_origin: str
    suggested_destination: str
    suggested_quantity: int

    can_add_to_f8: bool
    already_added: bool = False
    action_message: Optional[str] = None

    draft_id: Optional[int] = None


class RiskDetailResponseSchema(BaseModel):

    current: RiskDetailCurrentSchema
    history: List[RiskDetailHistoryPointSchema]
    comparison: Optional[RiskDetailComparisonSchema] = None
    recommendation: Optional[RiskDetailRecommendationSchema] = None