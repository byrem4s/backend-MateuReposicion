from typing import List, Optional

from pydantic import BaseModel


class AlertSummaryDTO(BaseModel):

    critical: int
    high: int
    medium: int
    total: int


class AlertItemDTO(BaseModel):

    id: str
    risk_key: Optional[str] = None

    branch_id: Optional[str] = None
    branch: str

    product_code: Optional[str] = None
    size: Optional[str] = None

    priority: str
    type: str
    title: str

    sold: int
    sold_period_days: int
    stock: int
    average_velocity: float
    needed: int
    replenished: Optional[int] = 0

    residual_need: Optional[int] = None
    coverage_days: Optional[float] = None
    risk_days: int

    reason: str
    created_at: str


class AlertsResponseDTO(BaseModel):

    summary: AlertSummaryDTO
    alerts: List[AlertItemDTO]