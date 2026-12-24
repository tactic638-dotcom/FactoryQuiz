from collections.abc import Callable

from app.parsing.journal import JOURNALS
from app.storage.leases import CrawlLeases
from app.jobs.journal_page import parse_journal_page
from app.worker import leases, register_job, settings


def enqueue_due_journals(
    leases: CrawlLeases, interval_seconds: int, enqueue: Callable[[str, str], object]
) -> None:
    key = f"journal-schedule:{interval_seconds}"
    acquired_until = leases.claim(key, interval_seconds)
    if acquired_until is None:
        return
    try:
        for category, url in JOURNALS.items():
            enqueue(category, url)
    except Exception:
        leases.release(key, acquired_until)
        raise


@register_job
def enqueue_journals() -> None:
    enqueue_due_journals(leases, settings.interval_seconds, parse_journal_page)
