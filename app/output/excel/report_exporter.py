from app.core.paths import (
    ANALYSIS_TEMPLATE_FILE,
    get_output_path
)

from app.output.analysis_builder import (
    ANALYSIS_COLUMNS
)

from app.output.excel.excel_generator import (
    export_excel
)


def export_analysis_report(
    rows,
    file_name="analisis_reposicion.xlsx"
):

    output_path = get_output_path(
        file_name
    )

    return export_excel(
        rows=rows,
        output_path=output_path,
        columns=ANALYSIS_COLUMNS,
        template_path=ANALYSIS_TEMPLATE_FILE,
        sheet_name="Analisis",
        start_row=2
    )