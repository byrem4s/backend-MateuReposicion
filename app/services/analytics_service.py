from copy import deepcopy
from datetime import datetime

from app.engine.excel_loader import (
    load_stock_file,
    load_sales_files,
    load_deposito_file
)

from app.engine.demand_engine import (
    calculate_replenishment_needs
)

from app.engine.aggregation_engine import (
    build_home_summary,
    build_home_summary_from_cases,
    build_branches_dashboard,
    build_branch_detail,
    build_alerts,
    build_alert_response_from_cases,
    rebuild_alert_cases_from_f8,
    build_activity_feed,
    build_activity_dashboard
)

from app.db.repositories.analysis_snapshot_repository import (
    get_analysis_snapshot_by_execution_id,
    get_latest_analysis_snapshot
)

from app.services.activity_log_service import (
    get_operational_activity_dashboard,
    get_recent_home_activity
)

from app.services.f8_draft_service import (
    get_draft_by_execution_id
)

from app.engine.supply_engine import (
    apply_transfer_results_to_decisions,
    build_transfer_suggestions,
    normalize_transfer_suggestions
)

from app.core.paths import (
    STOCK_FILE,
    DEPOSITO_FILE,
    CURRENT_BATCH_SALES_DIR
)


DEPOSITO_PATH = DEPOSITO_FILE
STOCK_PATH = STOCK_FILE
SALES_FOLDER = CURRENT_BATCH_SALES_DIR


cached_analysis = None


def run_analysis(force_refresh=False):

    global cached_analysis

    if cached_analysis and not force_refresh:
        return cached_analysis

    stock_items = load_stock_file(
        str(STOCK_PATH)
    )

    sales_items = load_sales_files(
        str(SALES_FOLDER)
    )

    deposito_items = load_deposito_file(
        str(DEPOSITO_PATH)
    )

    decisions = calculate_replenishment_needs(
        stock_items=stock_items,
        sales_items=sales_items,
        deposito_items=deposito_items
    )

    # El motor de asignación descuenta stock mientras trabaja. Se le entregan
    # copias para que los datasets originales sigan representando el stock
    # cargado y puedan usarse para validación, reportes y alternativas.
    transfers = build_transfer_suggestions(
        decisions=decisions,
        stock_items=deepcopy(stock_items),
        deposito_items=deepcopy(deposito_items)
    )

    transfers = normalize_transfer_suggestions(
        transfers=transfers,
        stock_items=stock_items,
        deposito_items=deposito_items
    )

    apply_transfer_results_to_decisions(
        decisions=decisions,
        transfers=transfers
    )

    cached_analysis = {
        "decisions": decisions,
        "transfers": transfers,
        "stock_items": stock_items,
        "sales_items": sales_items,
        "deposito_items": deposito_items,
        "updated_at": datetime.now()
    }

    return cached_analysis


def get_branches_data(
    execution_id=None
):

    if execution_id is not None:

        snapshot = get_analysis_snapshot_by_execution_id(
            execution_id=execution_id
        )

        if snapshot is None:
            return None

        return snapshot.branches_snapshot or {}

    result = run_analysis()

    return build_branches_dashboard(
        decisions=result["decisions"],
        transfers=result["transfers"],
        stock_items=result["stock_items"],
        sales_items=result["sales_items"]
    )


def get_branch_detail_data(
    branch_id,
    execution_id=None
):

    if execution_id is not None:

        snapshot = get_analysis_snapshot_by_execution_id(
            execution_id=execution_id
        )

        if snapshot is None:
            return None

        details = snapshot.branch_details_snapshot or {}

        return details.get(
            branch_id
        )

    result = run_analysis()

    return build_branch_detail(
        branch_id=branch_id,
        decisions=result["decisions"],
        stock_items=result["stock_items"],
        sales_items=result["sales_items"]
    )


def get_home_data(
    execution_id=None
):

    snapshot = get_snapshot(
        execution_id=execution_id
    )

    if snapshot is not None:

        home_snapshot = dict(
            snapshot.home_snapshot or {}
        )

        cases = get_alert_cases_for_snapshot(
            snapshot
        )

        if cases:

            dynamic_home = build_home_summary_from_cases(
                cases=cases,
                last_update=home_snapshot.get(
                    "summary",
                    {}
                ).get(
                    "last_update"
                )
            )

            home_snapshot["summary"] = dynamic_home["summary"]
            home_snapshot["risks"] = dynamic_home["risks"]

        home_snapshot["recent_activity"] = get_recent_home_activity(
            limit=5,
            execution_id=(
                execution_id
                if execution_id is not None
                else None
            )
        )

        return home_snapshot

    if execution_id is not None:
        return None

    result = run_analysis()

    summary = build_home_summary(
        decisions=result["decisions"],
        transfers=result["transfers"],
        last_update=result.get("updated_at")
    )

    recent_activity = get_recent_home_activity(
        limit=5
    )

    return {
        "user": {
            "name": "Equipo",
            "branch": "Todas las sucursales"
        },
        "summary": summary["summary"],
        "risks": summary["risks"],
        "recent_activity": recent_activity
    }


def get_alerts_data(
    execution_id=None
):

    snapshot = get_snapshot(
        execution_id=execution_id
    )

    if snapshot is not None:

        cases = get_alert_cases_for_snapshot(
            snapshot
        )

        if cases:
            return build_alert_response_from_cases(
                cases=cases,
                include_cases=False
            )

        return snapshot.alerts_snapshot or {}

    if execution_id is not None:
        return None

    result = run_analysis()

    return build_alerts(
        decisions=result["decisions"],
        transfers=result["transfers"],
        stock_items=result["stock_items"],
        deposito_items=result["deposito_items"]
    )


def get_alert_case_data(
    risk_key,
    execution_id=None
):

    snapshot = get_snapshot(
        execution_id=execution_id
    )

    if snapshot is None:
        return None

    cases = get_alert_cases_for_snapshot(
        snapshot
    )

    for case in cases:

        if case.get("risk_key") == risk_key:
            return case

    return None


def get_alert_cases_for_snapshot(
    snapshot
):

    if snapshot is None:
        return []

    alerts_snapshot = snapshot.alerts_snapshot or {}

    cases = alerts_snapshot.get(
        "cases",
        []
    )

    if not cases:
        return alerts_snapshot.get(
            "alerts",
            []
        )

    draft = get_draft_by_execution_id(
        snapshot.execution_id
    )

    rows = (
        draft.get("rows", [])
        if draft is not None
        else None
    )

    return rebuild_alert_cases_from_f8(
        cases=cases,
        f8_rows=rows
    )


def get_snapshot(
    execution_id=None
):

    if execution_id is not None:
        return get_analysis_snapshot_by_execution_id(
            execution_id=execution_id
        )

    return get_latest_analysis_snapshot()


def get_activity_data(
    execution_id=None
):

    return get_operational_activity_dashboard(
        execution_id=execution_id
    )


def get_transfers_data():

    result = run_analysis()

    return result["transfers"]


def build_analysis_snapshots(
    result
):

    alerts_snapshot = build_alerts(
        decisions=result["decisions"],
        transfers=result["transfers"],
        stock_items=result["stock_items"],
        deposito_items=result["deposito_items"]
    )

    home_summary = build_home_summary_from_cases(
        cases=alerts_snapshot.get("cases", []),
        last_update=result.get("updated_at")
    )

    home_activity = build_activity_feed(
        result["decisions"]
    )

    home_snapshot = {
        "user": {
            "name": "Equipo",
            "branch": "Todas las sucursales"
        },
        "summary": home_summary["summary"],
        "risks": home_summary["risks"],
        "recent_activity": home_activity[:5]
    }

    branches_snapshot = build_branches_dashboard(
        decisions=result["decisions"],
        transfers=result["transfers"],
        stock_items=result["stock_items"],
        sales_items=result["sales_items"]
    )

    branch_details_snapshot = {}

    for branch in branches_snapshot.get(
        "ranking",
        []
    ):

        branch_id = branch.get(
            "id"
        )

        if branch_id is None:
            continue

        branch_detail = build_branch_detail(
            branch_id=branch_id,
            decisions=result["decisions"],
            stock_items=result["stock_items"],
            sales_items=result["sales_items"]
        )

        if branch_detail is not None:
            branch_details_snapshot[branch_id] = branch_detail

    activity_snapshot = build_activity_dashboard(
        decisions=result["decisions"],
        transfers=result["transfers"]
    )

    return {
        "home_snapshot": home_snapshot,
        "alerts_snapshot": alerts_snapshot,
        "branches_snapshot": branches_snapshot,
        "branch_details_snapshot": branch_details_snapshot,
        "activity_snapshot": activity_snapshot
    }
