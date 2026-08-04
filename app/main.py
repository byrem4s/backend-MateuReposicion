from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db.init_db import init_db
from app.core.v2_config import get_app_config
from app.api.middleware import authentication_middleware
from app.core.observability import request_context_middleware

from app.api.routes import (
    home_routes,
    alerts_routes,
    activity_routes,
    branches_routes,
    reports_routes,
    transfers_routes,
    uploads_routes,
    health_routes,
    pipeline_routes,
    export_routes,
    system_routes,
    analysis_snapshot_routes,
    kpi_history_routes,
    branch_health_history_routes,
    product_risk_history_routes,
    f8_draft_routes,
    alert_action_routes,
    risk_detail_routes,
    analysis_history_routes,
    report_automation_routes,
    notification_routes,
    v2_notification_routes,
    v2_intelligence_routes,
    auth_routes,
    excel_batch_routes,
    v2_routes
)


from app.services.report_automation_scheduler import (
    start_report_automation_scheduler,
    stop_report_automation_scheduler
)


@asynccontextmanager
async def lifespan(app):

    init_db()

    config = get_app_config()

    if config.enable_report_scheduler:
        start_report_automation_scheduler()

    yield

    if config.enable_report_scheduler:
        stop_report_automation_scheduler()

app = FastAPI(
    title="Retail Intelligence API",
    version="2.0.0",
    lifespan=lifespan
)

config = get_app_config()

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(config.cors_origins),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.middleware("http")(
    authentication_middleware
)
app.middleware("http")(
    request_context_middleware
)

app.include_router(home_routes.router)
app.include_router(alerts_routes.router)
app.include_router(activity_routes.router)
app.include_router(branches_routes.router)
app.include_router(reports_routes.router)
app.include_router(transfers_routes.router)
app.include_router(uploads_routes.router)
app.include_router(health_routes.router)
app.include_router(pipeline_routes.router)
app.include_router(export_routes.router)
app.include_router(system_routes.router)
app.include_router(analysis_snapshot_routes.router)
app.include_router(kpi_history_routes.router)
app.include_router(branch_health_history_routes.router)
app.include_router(product_risk_history_routes.router)
app.include_router(f8_draft_routes.router)
app.include_router(alert_action_routes.router)
app.include_router(risk_detail_routes.router)
app.include_router(analysis_history_routes.router)
app.include_router(report_automation_routes.router)
app.include_router(notification_routes.router)
app.include_router(v2_notification_routes.router)
app.include_router(v2_intelligence_routes.router)
app.include_router(auth_routes.router)
app.include_router(excel_batch_routes.router)
app.include_router(v2_routes.router)

@app.get("/")
def root():

    return {
        "status": "running",
        "system": "Retail Intelligence"
    }
