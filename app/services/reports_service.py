from pathlib import Path
from urllib.parse import quote
import shutil

from openpyxl import load_workbook

from app.core.paths import (
    OUTPUT_DIR,
    get_output_path
)

from app.db.repositories.export_snapshot_repository import (
    get_export_snapshots
)

from app.db.repositories.execution_repository import (
    get_execution_status_map
)

from app.core.execution_status import (
    EXECUTION_COMPLETED,
    normalize_execution_status
)

from app.services.report_automation_service import (
    get_report_automation_configuration_summary
)


OUTPUT_FOLDER = OUTPUT_DIR
PUBLIC_REPORTS_FOLDER = OUTPUT_FOLDER / "_public"


def get_reports_data(
    execution_id=None,
    report_type=None,
    status=None,
    date=None,
    search=None
):

    if execution_id is not None:

        reports = discover_reports_by_execution_id(
            execution_id=execution_id
        )

    else:

        reports = discover_reports()

    reports = apply_report_filters(
        reports=reports,
        report_type=report_type,
        status=status,
        date=date,
        search=search
    )

    latest = reports[0] if reports else None

    return {
        "latest": latest,
        "history": reports,
        "configuration": get_report_automation_configuration_summary()
    }


def discover_reports():

    OUTPUT_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    files = list(
        OUTPUT_FOLDER.glob("*.xlsx")
    )

    files.sort(
        key=lambda path: path.stat().st_mtime,
        reverse=True
    )

    report_execution_index = build_report_execution_index()

    execution_ids = {
        execution_id
        for execution_id in report_execution_index.values()
        if execution_id is not None
    }

    execution_status_map = get_execution_status_map(
        execution_ids
    )

    reports = []

    for path in files:

        stat = path.stat()

        metadata_path = path

        try:

            download_path = get_report_download_file_path(
                path.name
            )

            if download_path is not None:
                metadata_path = download_path

        except PermissionError:

            public_path = PUBLIC_REPORTS_FOLDER / path.name

            if public_path.exists():
                metadata_path = public_path

        execution_id = report_execution_index.get(
            path.name
        )

        status = get_report_status(
            execution_id=execution_id,
            execution_status_map=execution_status_map
        )

        reports.append({
            "id": path.name,
            "file_name": path.name,
            "created_at": format_date(
                stat.st_mtime
            ),
            "type": detect_report_type(
                path.name
            ),
            "sheets": get_excel_sheets_count(
                metadata_path
            ),
            "size": format_size(
                stat.st_size
            ),
            "status": status,
            "execution_id": execution_id,
            "file_path": str(path),
            "download_url": f"/reports/{quote(path.name)}/download"
        })

    return reports


def build_report_execution_index():

    snapshots = get_export_snapshots()

    index = {}

    for snapshot in snapshots:

        if snapshot.analysis_file_name:
            index[snapshot.analysis_file_name] = snapshot.execution_id

        if snapshot.transfer_file_name:
            index[snapshot.transfer_file_name] = snapshot.execution_id

    return index


def get_report_status(
    execution_id,
    execution_status_map
):

    if execution_id is None:
        return EXECUTION_COMPLETED

    status = execution_status_map.get(
        execution_id,
        EXECUTION_COMPLETED
    )

    return normalize_execution_status(
        status
    )


def get_report_file_path(
    report_id
):

    OUTPUT_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    safe_report_id = Path(
        report_id
    ).name

    file_path = get_output_path(
        safe_report_id
    )

    if not file_path.exists():
        return None

    if file_path.suffix.lower() != ".xlsx":
        return None

    return file_path


def get_report_download_file_path(
    report_id
):

    original_path = get_report_file_path(
        report_id
    )

    if original_path is None:
        return None

    PUBLIC_REPORTS_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    public_path = PUBLIC_REPORTS_FOLDER / original_path.name

    should_copy = (
        not public_path.exists()
        or original_path.stat().st_mtime > public_path.stat().st_mtime
    )

    if should_copy:

        try:

            shutil.copy2(
                original_path,
                public_path
            )

        except PermissionError:

            if public_path.exists():
                return public_path

            raise

    return public_path


def get_excel_sheets_count(
    path
):

    try:

        workbook = load_workbook(
            filename=path,
            read_only=True,
            data_only=True
        )

        sheets_count = len(
            workbook.sheetnames
        )

        workbook.close()

        return str(
            sheets_count
        )

    except Exception:

        return "-"


def format_size(
    size_bytes
):

    if size_bytes < 1024:
        return f"{size_bytes} B"

    size_kb = size_bytes / 1024

    if size_kb < 1024:
        return f"{size_kb:.1f} KB"

    size_mb = size_kb / 1024

    return f"{size_mb:.1f} MB"


def format_date(
    timestamp
):

    from datetime import datetime

    return datetime.fromtimestamp(
        timestamp
    ).strftime(
        "%d/%m/%Y %H:%M"
    )

def detect_report_type(
    file_name
):

    value = str(
        file_name
    ).lower()

    if "confirmado" in value:

        return "F8 confirmado"

    if "pedido_f8" in value or "f8" in value:

        return "Pedido F8"

    if "analisis" in value or "análisis" in value:

        return "Análisis"

    return "Reporte"

def discover_reports_by_execution_id(
    execution_id
):

    snapshots = get_export_snapshots()

    execution_status_map = get_execution_status_map()

    reports = []

    for snapshot in snapshots:

        if snapshot.execution_id != execution_id:
            continue

        status = execution_status_map.get(
            snapshot.execution_id,
            "COMPLETED"
        )

        if snapshot.analysis_file_name:

            reports.append(
                build_report_item_from_snapshot(
                    snapshot=snapshot,
                    file_name=snapshot.analysis_file_name,
                    report_type="Análisis",
                    status=status
                )
            )

        if snapshot.transfer_file_name:

            reports.append(
                build_report_item_from_snapshot(
                    snapshot=snapshot,
                    file_name=snapshot.transfer_file_name,
                    report_type=detect_report_type(
                        snapshot.transfer_file_name
                    ),
                    status=status
                )
            )

    reports.sort(
        key=lambda item: item["created_at"],
        reverse=True
    )

    return reports


def build_report_item_from_snapshot(
    snapshot,
    file_name,
    report_type,
    status
):

    file_path = get_report_file_path(
        file_name
    )

    size = "-"
    sheets = "-"

    if file_path is not None and file_path.exists():

        size = format_size(
            file_path.stat().st_size
        )

        sheets = get_excel_sheets_count(
            file_path
        )

    return {
        "id": file_name,
        "file_name": file_name,
        "created_at": snapshot.created_at.strftime(
            "%d/%m/%Y %H:%M"
        ),
        "type": report_type,
        "sheets": sheets,
        "size": size,
        "status": status,
        "execution_id": snapshot.execution_id,
        "file_path": str(
            file_path
        ) if file_path is not None else "",
        "download_url": f"/reports/{file_name}/download"
    }

def apply_report_filters(
    reports,
    report_type=None,
    status=None,
    date=None,
    search=None
):

    filtered = []

    for report in reports:

        if report_type and not matches_report_type(
            report=report,
            report_type=report_type
        ):
            continue

        if status and not matches_report_status(
            report=report,
            status=status
        ):
            continue

        if date and not matches_report_date(
            report=report,
            date=date
        ):
            continue

        if search and not matches_report_search(
            report=report,
            search=search
        ):
            continue

        filtered.append(
            report
        )

    return filtered


def matches_report_type(
    report,
    report_type
):

    expected = normalize_filter_value(
        report_type
    )

    if expected in [
        "",
        "todos",
        "all"
    ]:
        return True

    current = normalize_filter_value(
        report.get("type")
    )

    file_name = normalize_filter_value(
        report.get("file_name")
    )

    report_id = normalize_filter_value(
        report.get("id")
    )

    if expected in current:
        return True

    if expected == "analisis":

        return (
            "analisis" in current
            or "analisis" in file_name
            or "analisis" in report_id
        )

    if expected in [
        "pedido f8",
        "f8",
        "pedido_f8"
    ]:

        return (
            "pedido f8" in current
            or "pedido_f8" in file_name
            or "pedido_f8" in report_id
        )

    if expected in [
        "f8 confirmado",
        "confirmado",
        "pedido_f8_confirmado"
    ]:

        return (
            "confirmado" in current
            or "confirmado" in file_name
            or "confirmado" in report_id
        )

    return False


def matches_report_status(
    report,
    status
):

    expected = normalize_filter_value(
        status
    )

    if expected in [
        "",
        "todos",
        "all"
    ]:
        return True

    current = normalize_filter_value(
        report.get("status")
    )

    return expected == current


def matches_report_date(
    report,
    date
):

    if not date:
        return True

    expected = normalize_date_filter(
        date
    )

    if expected is None:
        return True

    created_at = str(
        report.get("created_at", "")
    )

    return created_at.startswith(
        expected
    )


def matches_report_search(
    report,
    search
):

    expected = normalize_filter_value(
        search
    )

    if expected == "":
        return True

    searchable = " ".join(
        [
            str(
                report.get("id", "")
            ),
            str(
                report.get("file_name", "")
            ),
            str(
                report.get("type", "")
            ),
            str(
                report.get("status", "")
            ),
            str(
                report.get("created_at", "")
            ),
            str(
                report.get("execution_id", "")
            )
        ]
    )

    searchable = normalize_filter_value(
        searchable
    )

    return expected in searchable


def normalize_filter_value(
    value
):

    if value is None:
        return ""

    return str(
        value
    ).strip().lower()


def normalize_date_filter(
    value
):

    """
    Recibe:
    2026-06-26

    Lo convierte a:
    26/06/2026

    Porque los reportes actualmente devuelven created_at como:
    26/06/2026 18:44
    """

    value = str(
        value
    ).strip()

    if len(value) != 10:
        return None

    parts = value.split(
        "-"
    )

    if len(parts) != 3:
        return None

    year, month, day = parts

    return f"{day}/{month}/{year}"