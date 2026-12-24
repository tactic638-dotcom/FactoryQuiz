from collections.abc import Callable
from functools import wraps
from typing import ParamSpec, TypeVar

from huey import SqliteHuey, crontab

from app.jobs.page_runner import PageRunner
from app.settings import Settings
from app.storage.articles import ArticleCategories
from app.storage.leases import CrawlLeases

settings = Settings.from_env()
settings.queue_db.parent.mkdir(parents=True, exist_ok=True)
huey = SqliteHuey("factoryquiz", filename=str(settings.queue_db), results=False)
store = ArticleCategories(settings.article_db)
store.initialize()
leases = CrawlLeases(settings.article_db)
leases.initialize()
runner = PageRunner(leases, settings.lease_seconds, settings.retry_seconds)


P = ParamSpec("P")
T = TypeVar("T")


def register_job(function: Callable[P, T], *, periodic: bool = False):
    @wraps(function)
    def entry_point(*args: P.args, **kwargs: P.kwargs) -> T:
        return function(*args, **kwargs)

    # Huey serializes module and function names into pending messages.
    entry_point.__module__ = "app.tasks"
    decorator = huey.periodic_task(crontab()) if periodic else huey.task()
    return decorator(entry_point)
