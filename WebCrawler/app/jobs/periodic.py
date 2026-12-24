from app.jobs.schedule import enqueue_journals
from app.worker import register_job


def check_journal_schedule() -> None:
    enqueue_journals()


check_journal_schedule = register_job(check_journal_schedule, periodic=True)
