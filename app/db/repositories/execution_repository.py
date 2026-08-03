from datetime import datetime

from app.db.database import SessionLocal

from app.db.models.execution_log_model import ExecutionLog


def create_execution_log(
    status="PENDING",
    message=None
):

    db = SessionLocal()

    try:

        execution = ExecutionLog(
            status=status,
            message=message,
            started_at=datetime.utcnow()
        )

        db.add(
            execution
        )

        db.commit()

        db.refresh(
            execution
        )

        return execution.id

    finally:

        db.close()


def update_execution_log(
    execution_id,
    status=None,
    message=None,
    error_code=None,
    analysis_report=None,
    transfer_report=None,
    finish=False
):

    db = SessionLocal()

    try:

        execution = db.query(
            ExecutionLog
        ).filter(
            ExecutionLog.id == execution_id
        ).first()

        if execution is None:
            return None

        if status is not None:
            execution.status = status

        if message is not None:
            execution.message = message

        if error_code is not None:
            execution.error_code = error_code

        if analysis_report is not None:
            execution.analysis_report = str(
                analysis_report
            )

        if transfer_report is not None:
            execution.transfer_report = str(
                transfer_report
            )

        if finish:
            execution.finished_at = datetime.utcnow()

            if execution.started_at is not None:
                execution.duration_seconds = int(
                    (
                        execution.finished_at
                        -
                        execution.started_at
                    ).total_seconds()
                )

        execution.updated_at = datetime.utcnow()

        db.commit()

        db.refresh(
            execution
        )

        return execution

    finally:

        db.close()


def mark_execution_failed(
    execution_id,
    message,
    error_code=None
):

    return update_execution_log(
        execution_id=execution_id,
        status="FAILED",
        message=message,
        error_code=error_code,
        finish=True
    )


def get_execution_log_by_id(
    execution_id
):

    db = SessionLocal()

    try:

        return db.query(
            ExecutionLog
        ).filter(
            ExecutionLog.id == execution_id
        ).first()

    finally:

        db.close()


def get_execution_logs(
    limit=50
):

    db = SessionLocal()

    try:

        return db.query(
            ExecutionLog
        ).order_by(
            ExecutionLog.created_at.desc()
        ).limit(
            limit
        ).all()

    finally:

        db.close()


def get_execution_status_map(
    execution_ids
):

    if not execution_ids:
        return {}

    db = SessionLocal()

    try:

        executions = db.query(
            ExecutionLog
        ).filter(
            ExecutionLog.id.in_(
                list(execution_ids)
            )
        ).all()

        return {
            execution.id: execution.status
            for execution in executions
        }

    finally:

        db.close()