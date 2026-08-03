from app.db.base import Base
from app.db.database import engine

from app.db.models import (
    ExecutionLog,
    ExportSnapshot,
    AnalysisSnapshot,
    F8Draft,
    F8DraftRow,
    ActivityLog,
    ReportAutomationConfig,
    ReportAutomationRun,
    Notification,
    AnalysisRunV2,
    AuditEventV2,
    BranchV2,
    BusinessRuleV2,
    DailySaleV2,
    ExcelBatchV2,
    ExcelSaleRowV2,
    ExcelStockRowV2,
    ExcelUploadV2,
    InventoryPositionV2,
    ProductVariantV2,
    PasswordResetTokenV2,
    RecommendationV2,
    RefreshSessionV2,
    TransferEventV2,
    TransferV2,
    UserNotificationV2,
    UserNotificationPreferenceV2,
    UserV2
)


def init_db():

    Base.metadata.create_all(
        bind=engine
    )

    from app.services.bootstrap_service import bootstrap_v2

    bootstrap_v2()
