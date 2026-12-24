import re
import time
from urllib.parse import urljoin, urlsplit

import httpx

ALLOWED_HOSTS = {"career.habr.com", "habr.com", "commons.wikimedia.org"}
MAX_HTML_BYTES = 8 * 1024 * 1024
MAX_DOWNLOAD_SECONDS = 45
MAX_REDIRECTS = 3
ARTICLE_PATH = re.compile(r"/ru/(?:companies/[a-zA-Z0-9_-]+/)?articles/([0-9]+)/?")


class UnsupportedPage(Exception):
    """A journal link resolves to a page outside the article format."""


def canonical_article_url(url: str, location: str) -> str | None:
    source = urlsplit(url)
    destination = urlsplit(urljoin(url, location))
    if (source.scheme, source.netloc) != ("https", "habr.com") or (
        destination.scheme, destination.netloc
    ) != ("https", "habr.com"):
        return None
    article = ARTICLE_PATH.fullmatch(source.path)
    if article is None:
        return None
    if destination.path.rstrip("/") == f"/ru/specials/{article[1]}":
        raise UnsupportedPage("Habr special project")
    canonical = ARTICLE_PATH.fullmatch(destination.path)
    if canonical and canonical[1] == article[1]:
        return f"https://habr.com{destination.path}"
    return None


def download(url: str) -> str:
    target = urlsplit(url)
    if target.scheme != "https" or target.netloc not in ALLOWED_HOSTS:
        raise ValueError("Unexpected crawler URL")
    time.sleep(1)
    deadline = time.monotonic() + MAX_DOWNLOAD_SECONDS
    for _ in range(MAX_REDIRECTS + 1):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError("HTML download deadline exceeded")
        with httpx.stream(
            "GET", url, timeout=min(remaining, 15), headers={"User-Agent": "FactoryQuizCrawler/1.0"}
        ) as response:
            location = response.headers.get("Location")
            canonical = canonical_article_url(url, location) if response.is_redirect and location else None
            if canonical:
                url = canonical
                continue
            response.raise_for_status()
            return read_html(response, deadline)
    raise ValueError("Too many article redirects")


def read_html(response: httpx.Response, deadline: float) -> str:
    if response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() not in {
        "text/html", "application/xhtml+xml",
    }:
        raise ValueError("Expected an HTML response")
    chunks = bytearray()
    for chunk in response.iter_bytes():
        if time.monotonic() > deadline:
            raise ValueError("HTML download deadline exceeded")
        if len(chunks) + len(chunk) > MAX_HTML_BYTES:
            raise ValueError("HTML response is too large")
        chunks.extend(chunk)
    return chunks.decode(response.encoding or "utf-8", errors="replace")
