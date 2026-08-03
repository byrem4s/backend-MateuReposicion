from app.core.paths import (
    STOCK_FILE,
    DEPOSITO_FILE,
    CURRENT_BATCH_SALES_DIR
)

from app.orchestrator.freshness_engine import (
    is_dataset_fresh
)


def discover_pipeline_datasets():

    sales_files = list(
        CURRENT_BATCH_SALES_DIR.glob("*.xlsx")
    )

    fresh_sales_files = [
        file
        for file in sales_files
        if is_dataset_fresh(file)
    ]

    return {
        "stock": STOCK_FILE.exists(),
        "deposito": DEPOSITO_FILE.exists(),
        "sales_ready": len(fresh_sales_files) > 0,
        "sales_files": sales_files,
        "fresh_sales_files": fresh_sales_files
    }