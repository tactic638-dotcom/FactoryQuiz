from datetime import datetime

from bs4 import BeautifulSoup

from app.models import Article, ArticleLink
from app.parsing.popularity import parse_popularity


def parse_article(html: str, link: ArticleLink) -> Article:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.select_one("h1.article-title")
    date = soup.select_one("article time[datetime]") or soup.select_one("time[datetime]")
    body = soup.select_one("#post-content-body")
    if title is None or date is None or body is None:
        raise ValueError(f"Missing article fields for {link.id}")

    for node in body.select("script, style, noscript"):
        node.decompose()
    block_tags = ("p", "h2", "h3", "h4", "li", "pre", "tr", "figcaption", "blockquote")
    blocks = body.select(", ".join(block_tags))
    lines = []
    sections = []
    heading = ""
    section_lines = []
    for block in blocks:
        if block.find_parent(["tr", "pre"]) is not None:
            continue
        if block.name == "tr":
            line = " | ".join(cell.get_text(" ", strip=True) for cell in block.find_all(["td", "th"], recursive=False))
        elif block.name == "pre":
            line = block.get_text().strip()
        else:
            line = " ".join(
                text.strip() for text in block.strings
                if text.strip() and text.find_parent(block_tags) is block
            )
        if line:
            lines.append(line)
            if block.name in {"h2", "h3", "h4"}:
                if section_lines:
                    sections.append({"heading": heading, "text": "\n\n".join(section_lines)})
                heading, section_lines = line, []
            else:
                section_lines.append(line)
    if section_lines:
        sections.append({"heading": heading, "text": "\n\n".join(section_lines)})
    text = "\n\n".join(lines) if lines else body.get_text(" ", strip=True)
    headline = title.get_text(" ", strip=True)
    if not headline or not text:
        raise ValueError(f"Empty article {link.id}")
    published_at = datetime.fromisoformat(date["datetime"]).isoformat()
    views, positive_votes = parse_popularity(soup)
    return Article(link, headline, published_at, text, views, positive_votes, tuple(sections))
