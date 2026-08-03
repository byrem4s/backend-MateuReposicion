# Calcula el estado operacional general del sistema.
from app.orchestrator.dataset_discovery import (
    discover_pipeline_datasets
)

from app.orchestrator.freshness_engine import (
    is_dataset_fresh
)


def get_system_health():

    datasets = discover_pipeline_datasets()

    stock_ok = datasets["stock"]

    deposito_ok = datasets["deposito"]

    sales_ok = datasets[
        "sales_ready"
    ]

    stock_fresh = is_dataset_fresh(
        "data/stock/Stock.xlsx"
    )

    return {

        "pipeline": (

            "HEALTHY"

            if (
                stock_ok
                and deposito_ok
                and sales_ok
                and stock_fresh
            )

            else "DEGRADED"
        ),

        "stock_dataset": (
            "OK"
            if stock_ok
            else "MISSING"
        ),

        "deposito_dataset": (
            "OK"
            if deposito_ok
            else "MISSING"
        ),

        "sales_dataset": (
            "OK"
            if sales_ok
            else "MISSING"
        ),

        "stock_freshness": (
            "FRESH"
            if stock_fresh
            else "STALE"
        )
    }