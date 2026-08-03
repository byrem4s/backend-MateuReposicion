# Genera warnings operacionales explícitos para el sistema.
from app.orchestrator.dataset_discovery import (
    discover_pipeline_datasets
)

from app.orchestrator.freshness_engine import (
    is_dataset_fresh
)


def get_operational_warnings():

    warnings = []

    datasets = discover_pipeline_datasets()

    if not datasets["stock"]:

        warnings.append(
            "Stock dataset missing"
        )

    if not datasets["deposito"]:

        warnings.append(
            "Deposito dataset missing"
        )

    if not datasets["sales_ready"]:

        warnings.append(
            "Sales datasets missing"
        )

    if not is_dataset_fresh(
        "data/stock/Stock.xlsx"
    ):

        warnings.append(
            "Stock dataset outdated"
        )

    if len(warnings) == 0:

        warnings.append(
            "System operational"
        )

    return warnings