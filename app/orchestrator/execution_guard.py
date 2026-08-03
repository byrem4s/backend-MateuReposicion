from app.core.paths import (
    STOCK_FILE,
    DEPOSITO_FILE,
    CURRENT_BATCH_SALES_DIR
)

from app.core.exceptions import (
    PipelineException
)

from app.core.error_codes import (
    MISSING_STOCK_DATASET,
    MISSING_DEPOSITO_DATASET,
    MISSING_SALES_DATASET
)

from app.orchestrator.freshness_engine import (
    is_dataset_fresh
)


def validate_pipeline_execution():

    if not STOCK_FILE.exists():

        raise PipelineException(
            MISSING_STOCK_DATASET,
            f"Stock dataset missing: {STOCK_FILE}"
        )

    if not DEPOSITO_FILE.exists():

        raise PipelineException(
            MISSING_DEPOSITO_DATASET,
            f"Deposito dataset missing: {DEPOSITO_FILE}"
        )

    sales_files = list(
        CURRENT_BATCH_SALES_DIR.glob("*.xlsx")
    )

    if not sales_files:

        raise PipelineException(
            MISSING_SALES_DATASET,
            f"No hay archivos en el lote actual: {CURRENT_BATCH_SALES_DIR}"
        )

    fresh_sales_files = [
        file
        for file in sales_files
        if is_dataset_fresh(file)
    ]

    if not fresh_sales_files:

        raise PipelineException(
            MISSING_SALES_DATASET,
            f"Los archivos del lote actual están vencidos: {CURRENT_BATCH_SALES_DIR}"
        )

    return True