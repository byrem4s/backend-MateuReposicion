from apscheduler.schedulers.background import BackgroundScheduler

from app.services.report_automation_service import (
    check_and_run_scheduled_report
)


scheduler = None


def start_report_automation_scheduler():

    global scheduler

    if scheduler is not None:
        return

    scheduler = BackgroundScheduler()

    scheduler.add_job(
        check_and_run_scheduled_report,
        "interval",
        minutes=1,
        id="report_automation_check",
        replace_existing=True,
        max_instances=1
    )

    scheduler.start()

    print(
        "Report automation scheduler started"
    )


def stop_report_automation_scheduler():

    global scheduler

    if scheduler is None:
        return

    scheduler.shutdown(
        wait=False
    )

    scheduler = None

    print(
        "Report automation scheduler stopped"
    )   