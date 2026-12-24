import re
from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup

from app.models import ArticleLink

JOURNALS = {
    "salary": "https://career.habr.com/journal/salary",
    "professions": "https://career.habr.com/journal/professions",
}
ARTICLE_PATH = re.compile(r"/ru/(?:companies/habr_career/)?articles/([0-9]+)/?")


def parse_journal(html: str, url: str) -> tuple[list[ArticleLink], str | None]:
    soup = BeautifulSoup(html, "html.parser")
    links: dict[int, ArticleLink] = {}
    for anchor in soup.select(".title a[href]"):
        target = urlsplit(urljoin(url, anchor["href"]))
        if target.scheme != "https" or target.netloc != "habr.com":
            continue
        match = ARTICLE_PATH.fullmatch(target.path)
        if match:
            article_id = int(match[1])
            links[article_id] = ArticleLink(article_id, f"https://habr.com{target.path.rstrip('/')}/")

    current = urlsplit(url)
    page = int(parse_qs(current.query).get("page", ["1"])[0])
    for anchor in soup.select('a[href*="page="]'):
        target = urlsplit(urljoin(url, anchor["href"]))
        if (
            (target.scheme, target.netloc, target.path) == (current.scheme, current.netloc, current.path)
            and parse_qs(target.query).get("page") == [str(page + 1)]
        ):
            return list(links.values()), f"{current.scheme}://{current.netloc}{current.path}?page={page + 1}"
    return list(links.values()), None
