from copy import copy
from pathlib import Path

from openpyxl import Workbook, load_workbook


def export_excel(
    rows,
    output_path,
    columns=None,
    template_path=None,
    sheet_name="Analisis",
    start_row=2
):

    output_path = Path(
        output_path
    )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    columns = columns or []

    workbook, worksheet = load_template_or_create_workbook(
        template_path=template_path,
        sheet_name=sheet_name
    )

    ensure_headers(
        worksheet=worksheet,
        columns=columns
    )

    clear_existing_data(
        worksheet=worksheet,
        start_row=start_row,
        columns_count=len(columns)
    )

    write_rows(
        worksheet=worksheet,
        rows=rows or [],
        columns=columns,
        start_row=start_row
    )

    apply_basic_layout(
        worksheet=worksheet,
        columns=columns,
        start_row=start_row,
        rows_count=len(rows or [])
    )

    workbook.save(
        output_path
    )

    workbook.close()

    return str(
        output_path
    )


def load_template_or_create_workbook(
    template_path,
    sheet_name
):

    if template_path is not None and Path(template_path).exists():

        workbook = load_workbook(
            filename=template_path
        )

        if sheet_name in workbook.sheetnames:
            worksheet = workbook[sheet_name]
        else:
            worksheet = workbook.active

        return workbook, worksheet

    workbook = Workbook()

    worksheet = workbook.active
    worksheet.title = sheet_name

    return workbook, worksheet


def ensure_headers(
    worksheet,
    columns
):

    if not columns:
        return

    for index, column in enumerate(
        columns,
        start=1
    ):

        cell = worksheet.cell(
            row=1,
            column=index
        )

        if cell.value is None or str(cell.value).strip() == "":
            cell.value = column


def clear_existing_data(
    worksheet,
    start_row,
    columns_count
):

    max_row = max(
        worksheet.max_row,
        start_row
    )

    for row_index in range(
        start_row,
        max_row + 1
    ):

        for column_index in range(
            1,
            columns_count + 1
        ):

            worksheet.cell(
                row=row_index,
                column=column_index
            ).value = None


def write_rows(
    worksheet,
    rows,
    columns,
    start_row
):

    for row_offset, row_data in enumerate(
        rows
    ):

        excel_row = start_row + row_offset

        copy_style_from_template_row(
            worksheet=worksheet,
            source_row=start_row,
            target_row=excel_row,
            columns_count=len(columns)
        )

        for column_index, column_name in enumerate(
            columns,
            start=1
        ):

            worksheet.cell(
                row=excel_row,
                column=column_index
            ).value = normalize_cell_value(
                row_data.get(
                    column_name,
                    ""
                )
            )


def copy_style_from_template_row(
    worksheet,
    source_row,
    target_row,
    columns_count
):

    if target_row == source_row:
        return

    for column_index in range(
        1,
        columns_count + 1
    ):

        source_cell = worksheet.cell(
            row=source_row,
            column=column_index
        )

        target_cell = worksheet.cell(
            row=target_row,
            column=column_index
        )

        if source_cell.has_style:
            target_cell._style = copy(
                source_cell._style
            )

        if source_cell.number_format:
            target_cell.number_format = source_cell.number_format

        if source_cell.alignment:
            target_cell.alignment = copy(
                source_cell.alignment
            )

        if source_cell.border:
            target_cell.border = copy(
                source_cell.border
            )

        if source_cell.fill:
            target_cell.fill = copy(
                source_cell.fill
            )

        if source_cell.font:
            target_cell.font = copy(
                source_cell.font
            )


def apply_basic_layout(
    worksheet,
    columns,
    start_row,
    rows_count
):

    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = build_filter_range(
        columns_count=len(columns),
        rows_count=max(
            rows_count,
            1
        )
    )

    for column_cells in worksheet.columns:

        max_length = 0

        column_letter = column_cells[0].column_letter

        for cell in column_cells:

            value = cell.value

            if value is None:
                continue

            max_length = max(
                max_length,
                len(
                    str(value)
                )
            )

        width = min(
            max(
                max_length + 2,
                12
            ),
            45
        )

        worksheet.column_dimensions[
            column_letter
        ].width = width


def build_filter_range(
    columns_count,
    rows_count
):

    last_column = get_excel_column_letter(
        columns_count
    )

    last_row = rows_count + 1

    return f"A1:{last_column}{last_row}"


def get_excel_column_letter(
    column_number
):

    result = ""

    while column_number > 0:

        column_number, remainder = divmod(
            column_number - 1,
            26
        )

        result = chr(
            65 + remainder
        ) + result

    return result


def normalize_cell_value(
    value
):

    if value is None:
        return ""

    if isinstance(
        value,
        (
            int,
            float,
            str,
            bool
        )
    ):
        return value

    return str(
        value
    )