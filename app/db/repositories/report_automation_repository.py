from datetime import datetime

from app.db.database import (
    SessionLocal
)

from app.db.models.report_automation_model import (
    ReportAutomationConfig,
    ReportAutomationRun
)


DEFAULT_CONFIG_ID = 1


def get_or_create_report_automation_config():

    db = SessionLocal()

    try:

        config = db.query(
            ReportAutomationConfig
        ).filter(
            ReportAutomationConfig.id == DEFAULT_CONFIG_ID
        ).first()

        if config is None:

            config = ReportAutomationConfig(
                id=DEFAULT_CONFIG_ID,
                enabled=False,
                frequency="DAILY",
                hour=8,
                minute=30
            )

            db.add(
                config
            )

            db.commit()

            db.refresh(
                config
            )

        return config

    finally:

        db.close()


def update_report_automation_config(
    data
):

    db = SessionLocal()

    try:

        config = db.query(
            ReportAutomationConfig
        ).filter(
            ReportAutomationConfig.id == DEFAULT_CONFIG_ID
        ).first()

        if config is None:

            config = ReportAutomationConfig(
                id=DEFAULT_CONFIG_ID
            )

            db.add(
                config
            )

        for key, value in data.items():

            if hasattr(
                config,
                key
            ):

                setattr(
                    config,
                    key,
                    value
                )

        config.updated_at = datetime.utcnow()

        db.commit()

        db.refresh(
            config
        )

        return config

    finally:

        db.close()


def create_report_automation_run(
    status="RUNNING",
    message=None
):

    db = SessionLocal()

    try:

        run = ReportAutomationRun(
            status=status,
            message=message
        )

        db.add(
            run
        )

        db.commit()

        db.refresh(
            run
        )

        return run

    finally:

        db.close()


def update_report_automation_run(
    run_id,
    data
):

    db = SessionLocal()

    try:

        run = db.query(
            ReportAutomationRun
        ).filter(
            ReportAutomationRun.id == run_id
        ).first()

        if run is None:
            return None

        for key, value in data.items():

            if hasattr(
                run,
                key
            ):

                setattr(
                    run,
                    key,
                    value
                )

        db.commit()

        db.refresh(
            run
        )

        return run

    finally:

        db.close()


def get_report_automation_runs(
    limit=50
):

    db = SessionLocal()

    try:

        return db.query(
            ReportAutomationRun
        ).order_by(
            ReportAutomationRun.created_at.desc()
        ).limit(
            limit
        ).all()

    finally:

        db.close()