from datetime import date, datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BranchV2(Base):
    __tablename__ = "v2_branches"

    id = Column(Integer, primary_key=True)
    code = Column(String(80), nullable=False, unique=True, index=True)
    name = Column(String(160), nullable=False)
    is_depot = Column(Boolean, nullable=False, default=False)
    is_selling = Column(Boolean, nullable=False, default=True)
    business_group = Column(String(40), nullable=False, default="MATEU")
    branch_type = Column(String(40), nullable=False, default="LINE")
    discipline = Column(String(40), nullable=False, default="MULTI")
    sales_channel = Column(String(30), nullable=False, default="STORE")
    is_outlet = Column(Boolean, nullable=False, default=False)
    accepts_adult = Column(Boolean, nullable=False, default=True)
    accepts_kids = Column(Boolean, nullable=False, default=True)
    kids_profile = Column(String(30), nullable=False, default="LIMITED")
    working_days = Column(
        JSON,
        nullable=False,
        default=lambda: [0, 1, 2, 3, 4, 5],
    )
    demand_weight = Column(Float, nullable=False, default=1.0)
    outlet_priority = Column(Integer, nullable=True)
    distance_band = Column(String(30), nullable=False, default="NEAR")
    return_block_days = Column(Integer, nullable=False, default=7)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class UserV2(Base):
    __tablename__ = "v2_users"

    id = Column(Integer, primary_key=True)
    email = Column(String(255), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    first_name = Column(String(120), nullable=False)
    last_name = Column(String(120), nullable=False)
    role = Column(String(40), nullable=False, index=True)
    branch_id = Column(
        Integer,
        ForeignKey("v2_branches.id"),
        nullable=True,
        index=True,
    )
    active = Column(Boolean, nullable=False, default=True)
    protected = Column(Boolean, nullable=False, default=False)
    must_change_password = Column(Boolean, nullable=False, default=False)
    password_reset_requested_at = Column(DateTime(timezone=True), nullable=True)
    token_version = Column(Integer, nullable=False, default=1)
    created_by_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=True,
    )
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class RefreshSessionV2(Base):
    __tablename__ = "v2_refresh_sessions"

    id = Column(Integer, primary_key=True)
    jti = Column(String(80), nullable=False, unique=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=False,
        index=True,
    )
    token_hash = Column(String(64), nullable=False, unique=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class BusinessRuleV2(Base):
    __tablename__ = "v2_business_rules"

    key = Column(String(120), primary_key=True)
    value = Column(JSON, nullable=False)
    description = Column(Text, nullable=False)
    version = Column(Integer, nullable=False, default=1)
    updated_by_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=True,
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class ProductVariantV2(Base):
    __tablename__ = "v2_product_variants"
    __table_args__ = (
        UniqueConstraint(
            "sku",
            "size",
            name="uq_v2_product_variant_sku_size",
        ),
    )

    id = Column(Integer, primary_key=True)
    sku = Column(String(120), nullable=False, index=True)
    size = Column(String(60), nullable=False, index=True)
    category = Column(String(120), nullable=True)
    gender = Column(String(80), nullable=True)
    brand = Column(String(120), nullable=True)
    description = Column(Text, nullable=True)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class InventoryPositionV2(Base):
    __tablename__ = "v2_inventory_positions"
    __table_args__ = (
        UniqueConstraint(
            "branch_id",
            "product_variant_id",
            name="uq_v2_inventory_branch_variant",
        ),
    )

    id = Column(Integer, primary_key=True)
    branch_id = Column(
        Integer,
        ForeignKey("v2_branches.id"),
        nullable=False,
        index=True,
    )
    product_variant_id = Column(
        Integer,
        ForeignKey("v2_product_variants.id"),
        nullable=False,
        index=True,
    )
    physical_stock = Column(Integer, nullable=False, default=0)
    reserved_stock = Column(Integer, nullable=False, default=0)
    inbound_stock = Column(Integer, nullable=False, default=0)
    outbound_stock = Column(Integer, nullable=False, default=0)
    source = Column(String(40), nullable=False, default="MANUAL")
    source_updated_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class DailySaleV2(Base):
    __tablename__ = "v2_daily_sales"
    __table_args__ = (
        UniqueConstraint(
            "branch_id",
            "product_variant_id",
            "sale_date",
            name="uq_v2_sale_branch_variant_date",
        ),
    )

    id = Column(Integer, primary_key=True)
    branch_id = Column(
        Integer,
        ForeignKey("v2_branches.id"),
        nullable=False,
        index=True,
    )
    product_variant_id = Column(
        Integer,
        ForeignKey("v2_product_variants.id"),
        nullable=False,
        index=True,
    )
    sale_date = Column(Date, nullable=False, default=date.today, index=True)
    units = Column(Integer, nullable=False, default=0)
    had_stock = Column(Boolean, nullable=False, default=True)
    source = Column(String(40), nullable=False, default="MANUAL")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class AnalysisRunV2(Base):
    __tablename__ = "v2_analysis_runs"

    id = Column(Integer, primary_key=True)
    status = Column(String(30), nullable=False, default="COMPLETED")
    algorithm_version = Column(String(40), nullable=False)
    rule_snapshot = Column(JSON, nullable=False)
    input_hash = Column(String(64), nullable=False, index=True)
    source_updated_at = Column(DateTime(timezone=True), nullable=True)
    created_by_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=False,
    )
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class RecommendationV2(Base):
    __tablename__ = "v2_recommendations"

    id = Column(Integer, primary_key=True)
    run_id = Column(
        Integer,
        ForeignKey("v2_analysis_runs.id"),
        nullable=False,
        index=True,
    )
    origin_branch = Column(String(80), nullable=False)
    destination_branch = Column(String(80), nullable=False)
    sku = Column(String(120), nullable=False, index=True)
    size = Column(String(60), nullable=False, index=True)
    needed_quantity = Column(Integer, nullable=False)
    recommended_quantity = Column(Integer, nullable=False)
    fulfillment_status = Column(String(30), nullable=False)
    priority_score = Column(Float, nullable=False, default=0)
    reason = Column(Text, nullable=False)
    source_type = Column(String(30), nullable=False, default="ALGORITHM")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class TransferV2(Base):
    __tablename__ = "v2_transfers"

    id = Column(Integer, primary_key=True)
    public_id = Column(
        String(40),
        nullable=False,
        unique=True,
        default=lambda: str(uuid4()),
        index=True,
    )
    recommendation_id = Column(
        Integer,
        ForeignKey("v2_recommendations.id"),
        nullable=True,
    )
    origin_branch_id = Column(
        Integer,
        ForeignKey("v2_branches.id"),
        nullable=False,
        index=True,
    )
    destination_branch_id = Column(
        Integer,
        ForeignKey("v2_branches.id"),
        nullable=False,
        index=True,
    )
    sku = Column(String(120), nullable=False, index=True)
    size = Column(String(60), nullable=False, index=True)
    transfer_type = Column(String(40), nullable=False, default="F8")
    status = Column(String(40), nullable=False, default="RECOMMENDED")
    fulfillment_status = Column(String(30), nullable=False, default="UNFILLED")
    needed_quantity = Column(Integer, nullable=False)
    requested_quantity = Column(Integer, nullable=False)
    approved_quantity = Column(Integer, nullable=True)
    dispatched_quantity = Column(Integer, nullable=True)
    received_quantity = Column(Integer, nullable=True)
    rejection_reason = Column(Text, nullable=True)
    discrepancy_note = Column(Text, nullable=True)
    request_note = Column(Text, nullable=True)
    estimated_delivery_date = Column(Date, nullable=True)
    version = Column(Integer, nullable=False, default=1)
    created_by_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=False,
    )
    approved_by_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=True,
    )
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    dispatched_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class TransferEventV2(Base):
    __tablename__ = "v2_transfer_events"

    id = Column(Integer, primary_key=True)
    transfer_id = Column(
        Integer,
        ForeignKey("v2_transfers.id"),
        nullable=False,
        index=True,
    )
    event_type = Column(String(50), nullable=False)
    from_status = Column(String(40), nullable=True)
    to_status = Column(String(40), nullable=False)
    payload = Column(JSON, nullable=False, default=dict)
    actor_user_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=False,
    )
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class AuditEventV2(Base):
    __tablename__ = "v2_audit_events"

    id = Column(Integer, primary_key=True)
    actor_user_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=True,
    )
    action = Column(String(100), nullable=False, index=True)
    entity_type = Column(String(80), nullable=False)
    entity_id = Column(String(80), nullable=True)
    payload = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class ExcelBatchV2(Base):
    __tablename__ = "v2_excel_batches"

    id = Column(Integer, primary_key=True)
    public_id = Column(
        String(40),
        nullable=False,
        unique=True,
        default=lambda: str(uuid4()),
        index=True,
    )
    mode = Column(String(30), nullable=False, index=True)
    status = Column(String(30), nullable=False, default="DRAFT", index=True)
    period_from = Column(Date, nullable=False)
    period_to = Column(Date, nullable=False)
    enforce_sales_period = Column(Boolean, nullable=False, default=False)
    expected_branch_codes = Column(JSON, nullable=False, default=list)
    stock_snapshot_at = Column(DateTime(timezone=True), nullable=True)
    catalog_snapshot_at = Column(DateTime(timezone=True), nullable=True)
    analysis_snapshot = Column(JSON, nullable=False, default=dict)
    run_id = Column(
        Integer,
        ForeignKey("v2_analysis_runs.id"),
        nullable=True,
        index=True,
    )
    error_summary = Column(Text, nullable=True)
    created_by_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=False,
    )
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    f8_revision = Column(Integer, nullable=False, default=0)
    accepted_revision = Column(Integer, nullable=True)
    accepted_at = Column(DateTime(timezone=True), nullable=True)
    accepted_by_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=True,
    )
    distributed_at = Column(DateTime(timezone=True), nullable=True)
    distributed_by_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=True,
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class ExcelUploadV2(Base):
    __tablename__ = "v2_excel_uploads"
    __table_args__ = (
        UniqueConstraint(
            "batch_id",
            "scope_key",
            name="uq_v2_excel_upload_batch_scope",
        ),
    )

    id = Column(Integer, primary_key=True)
    batch_id = Column(
        Integer,
        ForeignKey("v2_excel_batches.id"),
        nullable=False,
        index=True,
    )
    file_type = Column(String(20), nullable=False)
    scope_key = Column(String(120), nullable=False)
    branch_id = Column(
        Integer,
        ForeignKey("v2_branches.id"),
        nullable=True,
        index=True,
    )
    original_filename = Column(String(255), nullable=False)
    sha256 = Column(String(64), nullable=False)
    row_count = Column(Integer, nullable=False, default=0)
    status = Column(String(30), nullable=False, default="VALID")
    errors = Column(JSON, nullable=False, default=list)
    uploaded_by_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=False,
    )
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class ExcelSaleRowV2(Base):
    __tablename__ = "v2_excel_sale_rows"
    __table_args__ = (
        UniqueConstraint(
            "batch_id",
            "branch_id",
            "sku",
            "size",
            name="uq_v2_excel_sale_batch_branch_variant",
        ),
    )

    id = Column(Integer, primary_key=True)
    batch_id = Column(
        Integer,
        ForeignKey("v2_excel_batches.id"),
        nullable=False,
        index=True,
    )
    upload_id = Column(
        Integer,
        ForeignKey("v2_excel_uploads.id"),
        nullable=False,
        index=True,
    )
    branch_id = Column(
        Integer,
        ForeignKey("v2_branches.id"),
        nullable=False,
        index=True,
    )
    source_item_id = Column(String(80), nullable=True, index=True)
    sku = Column(String(120), nullable=False, index=True)
    size = Column(String(60), nullable=False, index=True)
    size_system = Column(String(40), nullable=True)
    units_sold = Column(Integer, nullable=False)
    gross_units_sold = Column(Integer, nullable=False, default=0)
    returned_units = Column(Integer, nullable=False, default=0)
    net_sales_amount = Column(Float, nullable=True)
    days_with_stock = Column(Integer, nullable=True)
    brand = Column(String(120), nullable=True)
    category = Column(String(120), nullable=True)
    discipline = Column(String(120), nullable=True)
    gender = Column(String(80), nullable=True)
    group_1 = Column(String(120), nullable=True)
    group_2 = Column(String(120), nullable=True)
    group_3 = Column(String(160), nullable=True)
    price_list = Column(String(120), nullable=True)
    retail_price = Column(Float, nullable=True)
    days_since_last_sale = Column(Integer, nullable=True)
    description = Column(Text, nullable=True)
    source_row = Column(Integer, nullable=False)


class ExcelStockRowV2(Base):
    __tablename__ = "v2_excel_stock_rows"
    __table_args__ = (
        UniqueConstraint(
            "batch_id",
            "branch_id",
            "sku",
            "size",
            name="uq_v2_excel_stock_batch_branch_variant",
        ),
    )

    id = Column(Integer, primary_key=True)
    batch_id = Column(
        Integer,
        ForeignKey("v2_excel_batches.id"),
        nullable=False,
        index=True,
    )
    upload_id = Column(
        Integer,
        ForeignKey("v2_excel_uploads.id"),
        nullable=False,
        index=True,
    )
    branch_id = Column(
        Integer,
        ForeignKey("v2_branches.id"),
        nullable=False,
        index=True,
    )
    source_item_id = Column(String(80), nullable=True, index=True)
    sku = Column(String(120), nullable=False, index=True)
    size = Column(String(60), nullable=False, index=True)
    size_system = Column(String(40), nullable=True)
    physical_stock = Column(Integer, nullable=False)
    reserved_stock = Column(Integer, nullable=False, default=0)
    inbound_stock = Column(Integer, nullable=False, default=0)
    outbound_stock = Column(Integer, nullable=False, default=0)
    brand = Column(String(120), nullable=True)
    category = Column(String(120), nullable=True)
    discipline = Column(String(120), nullable=True)
    gender = Column(String(80), nullable=True)
    group_1 = Column(String(120), nullable=True)
    group_2 = Column(String(120), nullable=True)
    group_3 = Column(String(160), nullable=True)
    price_list = Column(String(120), nullable=True)
    retail_price = Column(Float, nullable=True)
    days_since_last_sale = Column(Integer, nullable=True)
    description = Column(Text, nullable=True)
    source_row = Column(Integer, nullable=False)


class ExcelCatalogRowV2(Base):
    __tablename__ = "v2_excel_catalog_rows"
    __table_args__ = (
        UniqueConstraint(
            "batch_id",
            "sku",
            name="uq_v2_excel_catalog_batch_sku",
        ),
    )

    id = Column(Integer, primary_key=True)
    batch_id = Column(
        Integer,
        ForeignKey("v2_excel_batches.id"),
        nullable=False,
        index=True,
    )
    upload_id = Column(
        Integer,
        ForeignKey("v2_excel_uploads.id"),
        nullable=False,
        index=True,
    )
    source_item_id = Column(String(80), nullable=True, index=True)
    sku = Column(String(120), nullable=False, index=True)
    category = Column(String(120), nullable=True)
    gender = Column(String(80), nullable=True)
    discipline = Column(String(120), nullable=True)
    group_1 = Column(String(120), nullable=True)
    group_2 = Column(String(120), nullable=True)
    group_3 = Column(String(160), nullable=True)
    price_list = Column(String(120), nullable=True)
    retail_price = Column(Float, nullable=True)
    days_since_last_sale = Column(Integer, nullable=True)
    brand = Column(String(120), nullable=True)
    description = Column(Text, nullable=True)
    total_stock = Column(Integer, nullable=False, default=0)
    source_row = Column(Integer, nullable=False)


class UserNotificationV2(Base):
    __tablename__ = "v2_user_notifications"

    id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=False,
        index=True,
    )
    notification_type = Column(String(50), nullable=False, index=True)
    title = Column(String(180), nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String(20), nullable=False, default="INFO")
    batch_id = Column(
        Integer,
        ForeignKey("v2_excel_batches.id"),
        nullable=True,
        index=True,
    )
    transfer_id = Column(
        Integer,
        ForeignKey("v2_transfers.id"),
        nullable=True,
        index=True,
    )
    dedupe_key = Column(String(255), nullable=True, unique=True, index=True)
    is_read = Column(Boolean, nullable=False, default=False, index=True)
    read_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class UserNotificationPreferenceV2(Base):
    __tablename__ = "v2_user_notification_preferences"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "notification_type",
            name="uq_v2_user_notification_preference",
        ),
    )

    id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=False,
        index=True,
    )
    notification_type = Column(String(50), nullable=False, index=True)
    enabled = Column(Boolean, nullable=False, default=True)
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class PasswordResetTokenV2(Base):
    __tablename__ = "v2_password_reset_tokens"

    id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer,
        ForeignKey("v2_users.id"),
        nullable=False,
        index=True,
    )
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
