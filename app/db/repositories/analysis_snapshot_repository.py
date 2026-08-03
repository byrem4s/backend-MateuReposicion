from app.db.database import (
    SessionLocal
)

from app.db.models.analysis_snapshot_model import (
    AnalysisSnapshot
)


def create_analysis_snapshot(
    execution_id,
    home_snapshot,
    alerts_snapshot,
    branches_snapshot,
    branch_details_snapshot,
    activity_snapshot
):

    db = SessionLocal()

    try:

        existing_snapshot = db.query(
            AnalysisSnapshot
        ).filter(
            AnalysisSnapshot.execution_id == execution_id
        ).first()

        if existing_snapshot is not None:

            existing_snapshot.home_snapshot = home_snapshot
            existing_snapshot.alerts_snapshot = alerts_snapshot
            existing_snapshot.branches_snapshot = branches_snapshot
            existing_snapshot.branch_details_snapshot = branch_details_snapshot
            existing_snapshot.activity_snapshot = activity_snapshot

            db.commit()

            db.refresh(
                existing_snapshot
            )

            return existing_snapshot

        snapshot = AnalysisSnapshot(
            execution_id=execution_id,
            home_snapshot=home_snapshot,
            alerts_snapshot=alerts_snapshot,
            branches_snapshot=branches_snapshot,
            branch_details_snapshot=branch_details_snapshot,
            activity_snapshot=activity_snapshot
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


def get_analysis_snapshot_by_execution_id(
    execution_id
):

    db = SessionLocal()

    try:

        return db.query(
            AnalysisSnapshot
        ).filter(
            AnalysisSnapshot.execution_id == execution_id
        ).first()

    finally:

        db.close()


def get_latest_analysis_snapshot():

    db = SessionLocal()

    try:

        return db.query(
            AnalysisSnapshot
        ).order_by(
            AnalysisSnapshot.created_at.desc()
        ).first()

    finally:

        db.close()


def get_analysis_snapshots(
    limit=30
):

    db = SessionLocal()

    try:

        return db.query(
            AnalysisSnapshot
        ).order_by(
            AnalysisSnapshot.created_at.desc()
        ).limit(
            limit
        ).all()

    finally:

        db.close()