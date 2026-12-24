import logging
from collections.abc import Callable

from app.http import download
from app.jobs.article_page import parse_article_page
from app.jobs.page_runner import PageRunner
from app.models import ArticleLink
from app.parsing.journal import parse_journal
from app.services.articles import ArticleService, get_article_service
from app.storage.articles import ArticleCategories
from app.worker import register_job, runner, settings, store

logger = logging.getLogger(__name__)


def run_journal_page(
    category: str,
    url: str,
    categories: ArticleCategories,
    articles: ArticleService,
    runner: PageRunner,
    enqueue_article: Callable[[int, str], object],
    enqueue_next: Callable[[str], None],
    retry: Callable[[int], None],
) -> None:
    def fetch_and_parse() -> tuple[list[ArticleLink], str | None]:
        links, next_url = parse_journal(download(url), url)
        if not links:
            raise ValueError("No article links in the journal page")
        return links, next_url

    def persist(result: tuple[list[ArticleLink], str | None]) -> None:
        links, next_url = result
        categories.remember(category, links)
        known = articles.known_ids([link.id for link in links])
        logger.info("Journal parsed category=%s url=%s links=%s known=%s", category, url, len(links), len(known))
        for link in links:
            if link.id not in known:
                enqueue_article(link.id, link.url)
        if next_url is not None:
            enqueue_next(next_url)

    runner.run(f"journal:{url}", url, fetch_and_parse, persist, retry)


@register_job
def parse_journal_page(category: str, url: str, page: int = 1) -> None:
    def enqueue_next(next_url: str) -> None:
        if page < settings.max_pages:
            parse_journal_page(category, next_url, page + 1)

    def retry(delay: int) -> None:
        parse_journal_page.schedule(args=(category, url, page), delay=delay)

    run_journal_page(
        category, url, store, get_article_service(), runner, parse_article_page, enqueue_next, retry
    )
