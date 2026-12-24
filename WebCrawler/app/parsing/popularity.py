import re

from bs4 import BeautifulSoup


def parse_popularity(soup: BeautifulSoup) -> tuple[int | None, int | None]:
    views = None
    counter = soup.select_one(".tm-article-snippet .reach-counter .tm-icon-counter__value")
    if counter is None:
        counter = soup.select_one("article .reach-counter .tm-icon-counter__value")
    if counter is not None:
        raw = str(counter.get("title", counter.get_text(strip=True)))
        exact = re.sub(r"\s+", "", raw)
        if re.fullmatch(r"[0-9]+", exact):
            views = int(exact)

    meter = soup.select_one(".tm-votes-meter__value[title]")
    votes = re.search(r"\u2191\s*([0-9]+)", str(meter["title"])) if meter is not None else None
    return views, int(votes[1]) if votes else None
