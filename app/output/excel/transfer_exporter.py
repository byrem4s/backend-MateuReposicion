from app.core.paths import (
    F8_TEMPLATE_FILE,
    get_output_path
)

from app.output.transfer_builder import (
    F8_COLUMNS
)

from app.output.excel.excel_generator import (
    export_excel
)


def export_transfer_sheet(
    rows,
    file_name="pedido_f8.xlsx"
):

    output_path = get_output_path(
        file_name
    )

    return export_excel(
        rows=rows,
        output_path=output_path,
        columns=F8_COLUMNS,
        template_path=F8_TEMPLATE_FILE,
        sheet_name="Analisis",
        start_row=2
    )