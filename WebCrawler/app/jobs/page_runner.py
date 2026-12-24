import logging
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from math import ceil
from collections.abc import Callable
from typing import TypeVar

import httpx

from app.http import UnsupportedPage
from app.services.articles import ArticleStorageUnavailable
from app.storage.leases import CrawlLeases

logger = logging.getLogger(__name__)
T = TypeVar("T")


def retry_after(error: Exception, default: int) -> int:
    if not isinstance(error, httpx.HTTPStatusError):
        return default
    value = error.response.headers.get("Retry-After")
    if not value:
        return default
    try:
        try:
            delay = int(value)
        except ValueError:
            deadline = parsedate_to_datetime(value)
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=timezone.utc)
            delay = ceil((deadline - datetime.now(timezone.utc)).total_seconds())
        return max(default, min(delay, 86_400))
    except (ValueError, TypeError, OverflowError):
        return default


class PageRunner:
    def __init__(self, leases: CrawlLeases, lease_seconds: int, retry_seconds: int):
        self.leases = leases
        self.lease_seconds = lease_seconds
        self.retry_seconds = retry_seconds

    def run(
        self,
        key: str,
        url: str,
        fetch_and_parse: Callable[[], T],
        persist: Callable[[T], None],
        retry: Callable[[int], None],
    ) -> None:
        acquired_until = self.leases.claim(key, self.lease_seconds)
        if acquired_until is None:
            return
        keep_lease = False
        try:
            try:
                persist(fetch_and_parse())
            except UnsupportedPage as error:
                keep_lease = self.leases.defer(key, acquired_until, 86_400) is not None
                logger.info("Skipping page %s: %s", url, error)
            except (httpx.HTTPError, ValueError, ArticleStorageUnavailable) as error:
                delay = retry_after(error, self.retry_seconds)
                deferred_until = self.leases.defer(key, acquired_until, delay)
                if deferred_until is None:
                    return
                acquired_until = deferred_until
                logger.warning("Page %s failed, retry in %ss: %s", url, delay, error)
                retry(delay)
                keep_lease = True
        finally:
            if not keep_lease:
                self.leases.release(key, acquired_until)
