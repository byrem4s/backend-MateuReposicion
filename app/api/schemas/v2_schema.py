from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


class WorkingDaysMixin(BaseModel):
    @field_validator("working_days", check_fields=False)
    @classmethod
    def validate_working_days(cls, value):
        if value is None:
            return value
        normalized = sorted(set(value))
        if not normalized or any(day < 0 or day > 6 for day in normalized):
            raise ValueError("working_days debe contener dÃ­as Ãºnicos entre 0 y 6")
        return normalized


class BranchCreateSchema(WorkingDaysMixin):
    code: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=160)
    is_depot: bool = False
    is_selling: bool = True
    business_group: str = Field(default="MATEU", max_length=40)
    branch_type: str = Field(default="LINE", max_length=40)
    discipline: str = Field(default="MULTI", max_length=40)
    sales_channel: str = Field(default="STORE", max_length=30)
    is_outlet: bool = False
    accepts_adult: bool = True
    accepts_kids: bool = True
    kids_profile: str = Field(default="LIMITED", max_length=30)
    working_days: list[int] = Field(
        default_factory=lambda: [0, 1, 2, 3, 4, 5]
    )
    demand_weight: float = Field(default=1.0, ge=0.1, le=3.0)
    outlet_priority: int | None = Field(default=None, ge=1)
    distance_band: str = Field(default="NEAR", max_length=30)
    return_block_days: int = Field(default=7, ge=0, le=7)


class BranchUpdateSchema(WorkingDaysMixin):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    is_selling: bool | None = None
    business_group: str | None = Field(default=None, max_length=40)
    branch_type: str | None = Field(default=None, max_length=40)
    discipline: str | None = Field(default=None, max_length=40)
    sales_channel: str | None = Field(default=None, max_length=30)
    is_outlet: bool | None = None
    accepts_adult: bool | None = None
    accepts_kids: bool | None = None
    kids_profile: str | None = Field(default=None, max_length=30)
    working_days: list[int] | None = None
    demand_weight: float | None = Field(default=None, ge=0.1, le=3.0)
    outlet_priority: int | None = Field(default=None, ge=1)
    distance_band: str | None = Field(default=None, max_length=30)
    return_block_days: int | None = Field(default=None, ge=0, le=7)
    active: bool | None = None


class BranchSchema(BaseModel):
    id: int
    code: str
    name: str
    is_depot: bool
    is_selling: bool
    business_group: str
    branch_type: str
    discipline: str
    sales_channel: str
    is_outlet: bool
    accepts_adult: bool
    accepts_kids: bool
    kids_profile: str
    working_days: list[int]
    demand_weight: float
    outlet_priority: int | None
    distance_band: str
    return_block_days: int
    active: bool


class RuleSchema(BaseModel):
    key: str
    value: Any
    description: str
    version: int
    updated_at: datetime


class RuleUpdateSchema(BaseModel):
    value: Any


class DemandNeedSchema(BaseModel):
    branch: str
    sku: str
    size: str
    current_stock: int = Field(ge=0)
    target_stock: int = Field(ge=0)
    daily_demand_rate: float = Field(ge=0)
    priority_score: float = Field(default=0, ge=0)


class SupplyPositionSchema(BaseModel):
    branch: str
    sku: str
    size: str
    physical_stock: int = Field(ge=0)
    reserved_stock: int = Field(default=0, ge=0)
    outbound_stock: int = Field(default=0, ge=0)
    daily_demand_rate: float = Field(default=0, ge=0)
    is_depot: bool = False
    reserve_horizon_days: float | None = Field(default=None, ge=0)


class RecentTransferSchema(BaseModel):
    origin: str
    destination: str
    sku: str
    size: str
    age_days: int = Field(ge=0)
    block_days: int | None = Field(default=None, ge=0, le=7)


class OptimizerRequestSchema(BaseModel):
    needs: list[DemandNeedSchema]
    supplies: list[SupplyPositionSchema]
    recent_transfers: list[RecentTransferSchema] = Field(
        default_factory=list
    )
    source_updated_at: datetime | None = None


class RecommendationSchema(BaseModel):
    id: int | None = None
    origin: str
    destination: str
    sku: str
    size: str
    quantity: int
    needed_quantity: int
    fulfillment_status: str
    priority_score: float
    donor_reserve: int
    source_stock_after: int
    reason: str


class NeedResultSchema(BaseModel):
    branch: str
    sku: str
    size: str
    needed_quantity: int
    allocated_quantity: int
    residual_quantity: int
    fulfillment_status: str


class OptimizerResponseSchema(BaseModel):
    run_id: int | None = None
    algorithm_version: str
    recommendations: list[RecommendationSchema]
    needs: list[NeedResultSchema]


class TransferCreateSchema(BaseModel):
    origin_branch_id: int
    destination_branch_id: int
    sku: str = Field(min_length=1, max_length=120)
    size: str = Field(min_length=1, max_length=60)
    needed_quantity: int = Field(gt=0)
    requested_quantity: int = Field(gt=0)
    recommendation_id: int | None = None


class CustomerRequestCreateSchema(BaseModel):
    origin_branch_id: int
    destination_branch_id: int | None = None
    sku: str = Field(min_length=1, max_length=120)
    size: str = Field(min_length=1, max_length=60)
    quantity: int = Field(gt=0, le=100)
    note: str | None = Field(default=None, max_length=500)


class CustomerRequestOptionSchema(BaseModel):
    origin_branch_id: int
    origin_branch: str
    sku: str
    size: str
    description: str | None
    brand: str | None
    category: str | None
    available_quantity: int = Field(ge=1)


class VersionedActionSchema(BaseModel):
    version: int = Field(ge=1)


class ApproveTransferSchema(VersionedActionSchema):
    quantity: int | None = Field(default=None, gt=0)


class QuantityChangeSchema(VersionedActionSchema):
    quantity: int = Field(gt=0)


class DispatchTransferSchema(VersionedActionSchema):
    quantity: int | None = Field(default=None, gt=0)


class RejectTransferSchema(VersionedActionSchema):
    reason: str = Field(min_length=1, max_length=1000)


class ReceiveTransferSchema(VersionedActionSchema):
    received_quantity: int = Field(ge=0)
    discrepancy_note: str | None = Field(default=None, max_length=1000)


class TransferEventSchema(BaseModel):
    id: int
    event_type: str
    from_status: str | None
    to_status: str
    payload: dict
    actor_user_id: int
    created_at: datetime


class TransferSchema(BaseModel):
    id: int
    public_id: str
    recommendation_id: int | None
    origin_branch_id: int
    origin_branch: str
    destination_branch_id: int
    destination_branch: str
    sku: str
    size: str
    transfer_type: str
    status: str
    fulfillment_status: str
    needed_quantity: int
    requested_quantity: int
    approved_quantity: int | None
    dispatched_quantity: int | None
    received_quantity: int | None
    rejection_reason: str | None
    discrepancy_note: str | None
    request_note: str | None
    estimated_delivery_date: date | None
    version: int
    created_at: datetime
    approved_at: datetime | None
    dispatched_at: datetime | None
    completed_at: datetime | None
    updated_at: datetime
    events: list[TransferEventSchema]
