import sqlite3
from contextlib import closing
from pathlib import Path

from app.models import ArticleLink


class ArticleCategories:
    def __init__(self, path: Path):
        self.path = path

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS discovered_article_categories (
                    article_id INTEGER NOT NULL,
                    category TEXT NOT NULL,
                    PRIMARY KEY (article_id, category)
                );
            """)

    def remember(self, category: str, links: list[ArticleLink]) -> None:
        with closing(sqlite3.connect(self.path)) as conn, conn:
            for link in links:
                conn.execute(
                    "INSERT INTO discovered_article_categories VALUES (?, ?) ON CONFLICT DO NOTHING",
                    (link.id, category),
                )
