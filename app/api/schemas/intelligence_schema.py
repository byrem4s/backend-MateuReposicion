from datetime import date

from pydantic import BaseModel, Field


class IntelligenceBatchSchema(BaseModel):
    id: int
    period_from: date
    period_to: date
    mode: str
    distributed: bool


class IntelligenceMetricsSchema(BaseModel):
    health_score: int = Field(ge=0, le=100)
    health_status: str
    needs: int = Field(ge=0)
    needed_units: int = Field(ge=0)
    allocated_units: int = Field(ge=0)
    unresolved_units: int = Field(ge=0)
    complete_products: int = Field(ge=0)
    partial_products: int = Field(ge=0)
    unfilled_products: int = Field(ge=0)
    outlet_conflicts: int = Field(ge=0)


class IntelligenceTrendPointSchema(BaseModel):
    batch_id: int
    period_to: date
    health_score: int = Field(ge=0, le=100)


class BranchHealthSchema(BaseModel):
    branch_id: int
    branch_code: str
    branch_name: str
    is_outlet: bool
    health_score: int = Field(ge=0, le=100)
    health_status: str
    previous_health_score: int | None = Field(default=None, ge=0, le=100)
    trend_delta: int | None = None
    needs: int = Field(ge=0)
    needed_units: int = Field(ge=0)
    allocated_units: int = Field(ge=0)
    unresolved_units: int = Field(ge=0)
    complete_products: int = Field(ge=0)
    partial_products: int = Field(ge=0)
    unfilled_products: int = Field(ge=0)
    outlet_conflicts: int = Field(ge=0)


class ProductAlertSchema(BaseModel):
    key: str
    severity: str
    branch_code: str
    branch_name: str
    sku: str
    size: str
    description: str | None = None
    brand: str | None = None
    category: str | None = None
    current_stock: int = Field(ge=0)
    target_stock: int = Field(ge=0)
    needed_quantity: int = Field(ge=0)
    allocated_quantity: int = Field(ge=0)
    residual_quantity: int = Field(ge=0)
    fulfillment_status: str
    reason_code: str
    reason: str
    recommendation: str
    product_segment: str | None = None
    evidence: list[str]


class F8ProductSchema(BaseModel):
    key: str
    branch_code: str
    branch_name: str
    sku: str
    size: str
    description: str | None = None
    brand: str | None = None
    category: str | None = None
    current_stock: int = Field(ge=0)
    target_stock: int = Field(ge=0)
    needed_quantity: int = Field(ge=0)
    allocated_quantity: int = Field(ge=0)
    residual_quantity: int = Field(ge=0)
    fulfillment_status: str
    origins: list[str]


class IntelligenceDashboardSchema(BaseModel):
    scope: str
    batch: IntelligenceBatchSchema | None
    metrics: IntelligenceMetricsSchema
    previous_health_score: int | None = Field(default=None, ge=0, le=100)
    trend_delta: int | None = None
    trend: list[IntelligenceTrendPointSchema]
    branches: list[BranchHealthSchema]
    alerts: list[ProductAlertSchema]
    products: list[F8ProductSchema]
