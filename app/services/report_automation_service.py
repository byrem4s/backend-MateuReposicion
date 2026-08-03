from datetime import datetime, timedelta

from app.db.repositories.report_automation_repository import (
    create_report_automation_run,
    get_or_create_report_automation_config,
    get_report_automation_runs,
    update_report_automation_config,
    update_report_automation_run
)

from app.orchestrator.pipeline_runner import (
    run_operational_pipeline
)


VALID_FREQUENCIES = {
    "DAILY",
    "WEEKLY"
}


def get_report_automation_config():

    config = get_or_create_report_automation_config()

    if config.next_run_at is None:

        next_run_at = calculate_next_run_at(
            frequency=config.frequency,
            hour=config.hour,
            minute=config.minute,
            weekday=config.weekday
        )

        config = update_report_automation_config(
            {
                "next_run_at": next_run_at
            }
        )

    return normalize_config(
        config
    )


def update_report_automation_settings(
    payload
):

    data = {}

    if "enabled" in payload:
        data["enabled"] = bool(
            payload["enabled"]
        )

    if "frequency" in payload:

        frequency = str(
            payload["frequency"]
        ).upper()

        if frequency not in VALID_FREQUENCIES:
            raise ValueError(
                "frequency debe ser DAILY o WEEKLY"
            )

        data["frequency"] = frequency

    if "hour" in payload:

        hour = int(
            payload["hour"]
        )

        if hour < 0 or hour > 23:
            raise ValueError(
                "hour debe estar entre 0 y 23"
            )

        data["hour"] = hour

    if "minute" in payload:

        minute = int(
            payload["minute"]
        )

        if minute < 0 or minute > 59:
            raise ValueError(
                "minute debe estar entre 0 y 59"
            )

        data["minute"] = minute

    if "weekday" in payload:

        weekday = payload["weekday"]

        if weekday is not None:

            weekday = int(
                weekday
            )

            if weekday < 0 or weekday > 6:
                raise ValueError(
                    "weekday debe estar entre 0 y 6"
                )

        data["weekday"] = weekday

    current = get_or_create_report_automation_config()

    next_run_at = calculate_next_run_at(
        frequency=data.get(
            "frequency",
            current.frequency
        ),
        hour=data.get(
            "hour",
            current.hour
        ),
        minute=data.get(
            "minute",
            current.minute
        ),
        weekday=data.get(
            "weekday",
            current.weekday
        )
    )

    data["next_run_at"] = next_run_at

    updated = update_report_automation_config(
        data
    )

    return normalize_config(
        updated
    )


def get_report_automation_history(
    limit=50
):

    runs = get_report_automation_runs(
        limit=limit
    )

    return {
        "runs": [
            normalize_run(
                run
            )
            for run in runs
        ]
    }


def run_report_automation_now():

    return run_automatic_report(
        manual=True
    )


def check_and_run_scheduled_report():

    config = get_or_create_report_automation_config()

    if not config.enabled:
        return None

    now = datetime.utcnow()

    if config.next_run_at is None:

        next_run_at = calculate_next_run_at(
            frequency=config.frequency,
            hour=config.hour,
            minute=config.minute,
            weekday=config.weekday,
            from_time=now
        )

        update_report_automation_config(
            {
                "next_run_at": next_run_at
            }
        )

        return None

    if config.next_run_at > now:
        return None

    return run_automatic_report(
        manual=False
    )


def run_automatic_report(
    manual=False
):

    started_at = datetime.utcnow()

    run = create_report_automation_run(
        status="RUNNING",
        message=(
            "Ejecución manual iniciada"
            if manual
            else "Ejecución automática iniciada"
        )
    )

    try:

        result = run_operational_pipeline()

        finished_at = datetime.utcnow()

        duration_seconds = (
            finished_at - started_at
        ).total_seconds()

        execution_id = None

        if isinstance(
            result,
            dict
        ):

            execution_id = result.get(
                "execution_id"
            )

        updated_run = update_report_automation_run(
            run_id=run.id,
            data={
                "execution_id": execution_id,
                "status": "COMPLETED",
                "message": (
                    "Reporte generado correctamente"
                    if not manual
                    else "Reporte manual generado correctamente"
                ),
                "finished_at": finished_at,
                "duration_seconds": duration_seconds
            }
        )

        config = get_or_create_report_automation_config()

        next_run_at = calculate_next_run_at(
            frequency=config.frequency,
            hour=config.hour,
            minute=config.minute,
            weekday=config.weekday,
            from_time=finished_at
        )

        update_report_automation_config(
            {
                "last_run_at": finished_at,
                "next_run_at": next_run_at
            }
        )

        return {
            "run": normalize_run(
                updated_run
            )
        }

    except Exception as error:

        finished_at = datetime.utcnow()

        duration_seconds = (
            finished_at - started_at
        ).total_seconds()

        updated_run = update_report_automation_run(
            run_id=run.id,
            data={
                "status": "FAILED",
                "message": str(
                    error
                ),
                "finished_at": finished_at,
                "duration_seconds": duration_seconds
            }
        )

        config = get_or_create_report_automation_config()

        next_run_at = calculate_next_run_at(
            frequency=config.frequency,
            hour=config.hour,
            minute=config.minute,
            weekday=config.weekday,
            from_time=finished_at
        )

        update_report_automation_config(
            {
                "last_run_at": finished_at,
                "next_run_at": next_run_at
            }
        )

        return {
            "run": normalize_run(
                updated_run
            )
        }


def calculate_next_run_at(
    frequency,
    hour,
    minute,
    weekday=None,
    from_time=None
):

    frequency = str(
        frequency or "DAILY"
    ).upper()

    base = from_time or datetime.utcnow()

    candidate = base.replace(
        hour=int(
            hour
        ),
        minute=int(
            minute
        ),
        second=0,
        microsecond=0
    )

    if frequency == "DAILY":

        if candidate <= base:
            candidate = candidate + timedelta(
                days=1
            )

        return candidate

    if frequency == "WEEKLY":

        target_weekday = weekday

        if target_weekday is None:
            target_weekday = 0

        days_ahead = target_weekday - candidate.weekday()

        if days_ahead < 0:
            days_ahead += 7

        candidate = candidate + timedelta(
            days=days_ahead
        )

        if candidate <= base:
            candidate = candidate + timedelta(
                days=7
            )

        return candidate

    if candidate <= base:
        candidate = candidate + timedelta(
            days=1
        )

    return candidate


def normalize_config(
    config
):

    return {
        "id": config.id,
        "enabled": bool(
            config.enabled
        ),
        "frequency": config.frequency,
        "hour": config.hour,
        "minute": config.minute,
        "weekday": config.weekday,
        "last_run_at": config.last_run_at,
        "next_run_at": config.next_run_at,
        "schedule_label": build_schedule_label(
            config
        ),
        "created_at": config.created_at,
        "updated_at": config.updated_at
    }


def normalize_run(
    run
):

    return {
        "id": run.id,
        "execution_id": run.execution_id,
        "status": run.status,
        "message": run.message,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "duration_seconds": run.duration_seconds,
        "created_at": run.created_at
    }


def build_schedule_label(
    config
):

    time_text = f"{config.hour:02d}:{config.minute:02d}"

    if config.frequency == "DAILY":

        return f"Todos los días a las {time_text}"

    if config.frequency == "WEEKLY":

        weekday_name = weekday_label(
            config.weekday
        )

        return f"Todos los {weekday_name} a las {time_text}"

    return f"Programado a las {time_text}"


def weekday_label(
    weekday
):

    labels = {
        0: "lunes",
        1: "martes",
        2: "miércoles",
        3: "jueves",
        4: "viernes",
        5: "sábados",
        6: "domingos"
    }

    return labels.get(
        weekday,
        "lunes"
    )


def get_report_automation_configuration_summary():

    config = get_report_automation_config()

    return {
        "schedule": config["schedule_label"],
        "notifications": True,
        "enabled": config["enabled"],
        "frequency": config["frequency"],
        "next_run_at": config["next_run_at"]
    }