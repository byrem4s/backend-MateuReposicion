from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"

STOCK_FILE = DATA_DIR / "stock" / "Stock.xlsx"
DEPOSITO_FILE = DATA_DIR / "deposito" / "Deposito.xlsx"
SALES_DIR = DATA_DIR / "sales"
UPLOADS_DIR = DATA_DIR / "uploads"
TEMPLATES_DIR = DATA_DIR / "templates"
ANALYSIS_TEMPLATE_FILE = TEMPLATES_DIR / "plantilla_analisis.xlsx"
F8_TEMPLATE_FILE = TEMPLATES_DIR / "plantilla_f8.xlsx"

CURRENT_BATCH_SALES_DIR = UPLOADS_DIR / "current_batch"

OUTPUT_DIR = PROJECT_ROOT / "outputs"


OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

SALES_DIR.mkdir(
    parents=True,
    exist_ok=True
)

UPLOADS_DIR.mkdir(
    parents=True,
        exist_ok=True
)

TEMPLATES_DIR.mkdir(
    parents=True,
    exist_ok=True
)

CURRENT_BATCH_SALES_DIR.mkdir(parents=True, exist_ok=True)



def get_output_path(
    file_name
):

    safe_name = Path(
        file_name
    ).name

    return OUTPUT_DIR / safe_name