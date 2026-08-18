from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.api.schemas.v2_schema import (
    NeedResultSchema,
    RecommendationSchema,
)


ExcelBatchMode = Literal["DISTRIBUTED", "CENTRALIZED"]


class ExcelBatchCreateSchema(BaseModel):
    mode: ExcelBatchMode
    period_from: date
    period_to: date
    enforce_sales_period: bool = False
    expected_branch_codes: list[str] | None = None

    @model_validator(mode="after")
    def validate_period(self):
        if self.period_to < self.period_from:
            raise ValueError("La fecha final no puede ser anterior a la inicial")
        if (self.period_to - self.period_from).days > 31:
            raise ValueError("Un lote no puede abarcar más de 32 días")
        if self.mode == "CENTRALIZED" and self.expected_branch_codes:
            raise ValueError(
                "El modo centralizado toma las sucursales desde el archivo"
            )
        return self


class ExcelUploadSchema(BaseModel):
    id: int
    file_type: str
    scope_key: str
    branch_code: str | None
    original_filename: str
    sha256: str
    row_count: int
    status: str
    errors: list
    uploaded_by_id: int
    created_at: datetime
    updated_at: datetime


class ExcelBatchSchema(BaseModel):
    id: int
    public_id: str
    mode: str
    status: str
    period_from: date
    period_to: date
    enforce_sales_period: bool
    expected_branch_codes: list[str]
    uploaded_branch_codes: list[str]
    missing_branch_codes: list[str]
    has_stock_snapshot: bool
    stock_snapshot_at: datetime | None
    has_catalog_snapshot: bool
    catalog_snapshot_at: datetime | None
    run_id: int | None
    error_summary: str | None
    created_by_id: int
    created_at: datetime
    completed_at: datetime | None
    f8_revision: int
    accepted_revision: int | None
    accepted_at: datetime | None
    accepted_by_id: int | None
    distributed_at: datetime | None
    distributed_by_id: int | None
    updated_at: datetime
    uploads: list[ExcelUploadSchema]


class ExcelBatchAnalysisSchema(BaseModel):
    batch: ExcelBatchSchema
    algorithm_version: str
    run_id: int
    recommendations: list[RecommendationSchema]
    needs: list[NeedResultSchema]
    metrics: dict


class ExcelBatchDistributionSchema(BaseModel):
    batch: ExcelBatchSchema
    transfers_created: int
    total_transfers: int


class F8RecommendationUpdateSchema(BaseModel):
    quantity: int = Field(ge=1)


class F8RecommendationCreateSchema(BaseModel):
    origin: str = Field(min_length=1, max_length=80)
    destination: str = Field(min_length=1, max_length=80)
    sku: str = Field(min_length=1, max_length=120)
    size: str = Field(min_length=1, max_length=60)
    quantity: int = Field(ge=1)


class F8RecommendationRowSchema(BaseModel):
    id: int
    origin: str
    destination: str
    sku: str
    size: str
    quantity: int = Field(ge=1)
    max_quantity: int = Field(ge=1)
    needed_quantity: int = Field(ge=1)
    fulfillment_status: str
    priority_score: float
    reason: str
    source_type: str = "ALGORITHM"


class F8RecommendationListSchema(BaseModel):
    editable: bool
    rows: list[F8RecommendationRowSchema]


class F8RecommendationPageSchema(BaseModel):
    editable: bool
    items: list[F8RecommendationRowSchema]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    has_next: bool
    has_previous: bool


class F8ManualVariantSchema(BaseModel):
    origin: str
    origin_name: str
    sku: str
    size: str
    description: str | None
    brand: str | None
    category: str | None
    available_quantity: int = Field(ge=0)


class F8ManualBranchSchema(BaseModel):
    code: str
    name: str
    is_outlet: bool


class F8ManualOptionsSchema(BaseModel):
    variants: list[F8ManualVariantSchema]
    destinations: list[F8ManualBranchSchema]


class F8ManualOptionsPageSchema(BaseModel):
    items: list[F8ManualVariantSchema]
    destinations: list[F8ManualBranchSchema]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    has_next: bool
    has_previous: bool


class ExcelFileErrorSchema(BaseModel):
    row: int | None = None
    field: str | None = None
    message: str


class ExcelFileValidationSchema(BaseModel):
    message: str
    errors: list[ExcelFileErrorSchema] = Field(default_factory=list)
