from datetime import datetime

from app.orchestrator.execution_guard import (
    validate_pipeline_execution
)

from app.services.analytics_service import (
    run_analysis,
    build_analysis_snapshots
)

from app.db.repositories.analysis_snapshot_repository import (
    create_analysis_snapshot
)

from app.core.exceptions import (
    PipelineException
)

from app.core.error_codes import (
    PIPELINE_EXECUTION_ERROR
)

from app.core.execution_status import (
    EXECUTION_PENDING,
    EXECUTION_RECEIVED,
    EXECUTION_PROCESSING,
    EXECUTION_GENERATED,
    EXECUTION_COMPLETED,
    EXECUTION_FAILED
)

from app.services.activity_log_service import (
    EVENT_PIPELINE_RECEIVED,
    EVENT_PIPELINE_VALIDATING,
    EVENT_PIPELINE_PROCESSING,
    EVENT_REPORTS_GENERATED,
    EVENT_PIPELINE_COMPLETED,
    EVENT_PIPELINE_FAILED,
    log_activity
)

from app.output.analysis_builder import (
    build_analysis_rows
)

from app.output.transfer_builder import (
    build_transfer_rows
)

from app.output.excel.transfer_exporter import (
    export_transfer_sheet
)

from app.output.excel.report_exporter import (
    export_analysis_report
)

from app.db.repositories.export_snapshot_repository import (
    create_export_snapshot
)

from app.db.repositories.execution_repository import (
    create_execution_log,
    update_execution_log,
    mark_execution_failed
)
from app.services.f8_draft_service import (
    create_draft_from_transfer_rows
)

from app.services.notification_service import (
    notify_pipeline_completed,
    notify_pipeline_failed,
    notify_reports_generated,
    notify_risks_from_alerts_snapshot
)


def build_report_file_names(
    execution_id
):

    timestamp = datetime.now().strftime(
        "%Y-%m-%d_%H%M%S"
    )

    analysis_file_name = (
        f"run_{execution_id}_analisis_reposicion_{timestamp}.xlsx"
    )

    transfer_file_name = (
        f"run_{execution_id}_pedido_f8_{timestamp}.xlsx"
    )

    return analysis_file_name, transfer_file_name


def run_operational_pipeline():

    execution_id = create_execution_log(
        status=EXECUTION_PENDING,
        message="Pipeline pendiente de ejecución"
    )

    log_activity(
        event_type=EVENT_PIPELINE_RECEIVED,
        title="Análisis recibido",
        description="El backend recibió una solicitud para ejecutar el pipeline.",
        status="RECEIVED",
        severity="INFO",
        source="PIPELINE",
        execution_id=execution_id
    )

    try:

        update_execution_log(
            execution_id=execution_id,
            status=EXECUTION_RECEIVED,
            message="Solicitud recibida. Validando archivos de entrada."
        )

        log_activity(
            event_type=EVENT_PIPELINE_VALIDATING,
            title="Validando archivos",
            description="Validando stock, depósito y archivos de venta cargados.",
            status="PROCESSING",
            severity="INFO",
            source="PIPELINE",
            execution_id=execution_id
        )

        validate_pipeline_execution()

        update_execution_log(
            execution_id=execution_id,
            status=EXECUTION_PROCESSING,
            message="Archivos validados. Ejecutando análisis."
        )

        log_activity(
            event_type=EVENT_PIPELINE_PROCESSING,
            title="Análisis en proceso",
            description="Archivos validados. Calculando necesidades, riesgos y sugerencias.",
            status="PROCESSING",
            severity="INFO",
            source="PIPELINE",
            execution_id=execution_id
        )

        result = run_analysis(
            force_refresh=True
        )

        analysis_rows = build_analysis_rows(
            decisions=result["decisions"],
            transfers=result["transfers"]
        )

        analysis_file_name, transfer_file_name = build_report_file_names(
            execution_id
        )

        report_path = export_analysis_report(
            rows=analysis_rows,
            file_name=analysis_file_name
        )

        transfer_rows = build_transfer_rows(
            result["transfers"]
        )

        transfer_path = export_transfer_sheet(
            rows=transfer_rows,
            file_name=transfer_file_name
        )

        create_draft_from_transfer_rows(
            execution_id=execution_id,
            transfer_rows=transfer_rows,
            initial_report=transfer_path
        )

        log_activity(
            event_type=EVENT_REPORTS_GENERATED,
            title="Reportes generados",
            description="Se generaron el análisis de reposición y el pedido F8 inicial.",
            status="GENERATED",
            severity="INFO",
            source="REPORTS",
            execution_id=execution_id,
            details={
                "analysis_report": str(report_path),
                "transfer_report": str(transfer_path)
            }
        )

        try:

            notify_reports_generated(
                execution_id=execution_id,
                analysis_report=report_path,
                transfer_report=transfer_path
            )

        except Exception:

            pass

        update_execution_log(
            execution_id=execution_id,
            status=EXECUTION_GENERATED,
            message="Reportes generados correctamente.",
            analysis_report=report_path,
            transfer_report=transfer_path
        )

        create_export_snapshot(
            execution_id=execution_id,
            analysis_report=report_path,
            transfer_report=transfer_path
        )

        snapshots = build_analysis_snapshots(
            result
        )

        create_analysis_snapshot(
            execution_id=execution_id,
            home_snapshot=snapshots["home_snapshot"],
            alerts_snapshot=snapshots["alerts_snapshot"],
            branches_snapshot=snapshots["branches_snapshot"],
            branch_details_snapshot=snapshots["branch_details_snapshot"],
            activity_snapshot=snapshots["activity_snapshot"]
        )

        try:

            notify_risks_from_alerts_snapshot(
                execution_id=execution_id,
                alerts_snapshot=snapshots["alerts_snapshot"]
            )

        except Exception:

            pass

        final_message = (
            f"Pipeline completed | "
            f"Analysis: {report_path} | "
            f"Transfers: {transfer_path}"
        )

        update_execution_log(
            execution_id=execution_id,
            status=EXECUTION_COMPLETED,
            message=final_message,
            analysis_report=report_path,
            transfer_report=transfer_path,
            finish=True
        )

        try:

            notify_pipeline_completed(
                execution_id=execution_id
            )

        except Exception:

            pass

        log_activity(
            event_type=EVENT_PIPELINE_COMPLETED,
            title="Análisis completado",
            description="El pipeline finalizó correctamente.",
            status="COMPLETED",
            severity="SUCCESS",
            source="PIPELINE",
            execution_id=execution_id,
            details={
                "analysis_report": str(report_path),
                "transfer_report": str(transfer_path)
            }
        )

        return {
            "executed": True,
            "execution_id": execution_id,
            "status": EXECUTION_COMPLETED,
            "message": final_message,
            "result": result
        }

    except PipelineException as error:

        mark_execution_failed(
            execution_id=execution_id,
            message=error.message,
            error_code=error.code
        )

        try:

            notify_pipeline_failed(
                execution_id=execution_id,
                message=error.message
            )

        except Exception:

            pass

        log_activity(
            event_type=EVENT_PIPELINE_FAILED,
            title="Error en el análisis",
            description=error.message,
            status="FAILED",
            severity="ERROR",
            source="PIPELINE",
            execution_id=execution_id,
            details={
                "error_code": error.code
            }
        )

        raise

    except Exception as error:

        mark_execution_failed(
            execution_id=execution_id,
            message=str(error),
            error_code=PIPELINE_EXECUTION_ERROR
        )

        try:

            notify_pipeline_failed(
                execution_id=execution_id,
                message=str(
                    error
                )
            )

        except Exception:

            pass

        log_activity(
            event_type=EVENT_PIPELINE_FAILED,
            title="Error inesperado en el análisis",
            description=str(error),
            status="FAILED",
            severity="ERROR",
            source="PIPELINE",
            execution_id=execution_id,
            details={
                "error_code": PIPELINE_EXECUTION_ERROR
            }
        )

        raise PipelineException(
            PIPELINE_EXECUTION_ERROR,
            str(error)
        )