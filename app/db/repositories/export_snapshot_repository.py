from pathlib import Path

from app.db.database import (
    SessionLocal
)

from app.db.models.export_snapshot_model import (
    ExportSnapshot
)


def create_export_snapshot(
    analysis_report,
    transfer_report,
    execution_id=None
):

    db = SessionLocal()

    try:

        analysis_report_str = str(
            analysis_report
        )

        transfer_report_str = str(
            transfer_report
        )

        snapshot = ExportSnapshot(
            execution_id=execution_id,
            analysis_report=analysis_report_str,
            transfer_report=transfer_report_str,
            analysis_file_name=Path(
                analysis_report_str
            ).name,
            transfer_file_name=Path(
                transfer_report_str
            ).name
        )

        db.add(
            snapshot
        )

        db.commit()

        db.refresh(
            snapshot
        )

        return snapshot

    finally:

        db.close()


def get_export_snapshots():

    db = SessionLocal()

    try:

        return db.query(
            ExportSnapshot
        ).order_by(
            ExportSnapshot.created_at.desc()
        ).all()

    finally:

        db.close()