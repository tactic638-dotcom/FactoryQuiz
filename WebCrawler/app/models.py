from dataclasses import dataclass


@dataclass(frozen=True)
class ArticleLink:
    id: int
    url: str


@dataclass(frozen=True)
class Article:
    link: ArticleLink
    title: str
    published_at: str
    text: str
    views: int | None = None
    positive_votes: int | None = None
    sections: tuple[dict[str, str], ...] = ()
