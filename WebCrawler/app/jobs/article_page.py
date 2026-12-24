from collections.abc import Callable

from app.http import download
from app.jobs.page_runner import PageRunner
from app.models import Article, ArticleLink
from app.parsing.article import parse_article
from app.services.articles import ArticleService, get_article_service
from app.worker import register_job, runner


def run_article_page(
    link: ArticleLink, store: ArticleService, runner: PageRunner, retry: Callable[[int], None]
) -> None:
    def fetch_and_parse() -> Article | None:
        if store.contains(link.id):
            return None
        return parse_article(download(link.url), link)

    def persist(article: Article | None) -> None:
        if article is not None:
            store.save(article)

    runner.run(f"article:{link.id}", link.url, fetch_and_parse, persist, retry)


@register_job
def parse_article_page(article_id: int, url: str) -> None:
    def retry(delay: int) -> None:
        parse_article_page.schedule(args=(article_id, url), delay=delay)

    run_article_page(ArticleLink(article_id, url), get_article_service(), runner, retry)
