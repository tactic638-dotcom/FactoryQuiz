import os
from dataclasses import dataclass
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@dataclass(frozen=True)
class Settings:
    article_db: Path
    queue_db: Path
    interval_seconds: int
    max_pages: int
    retry_seconds: int
    lease_seconds: int = 180

    @classmethod
    def from_env(cls) -> "Settings":
        settings = cls(
            article_db=Path(os.getenv("CRAWLER_DB_PATH", str(DATA_DIR / "articles.sqlite3"))),
            queue_db=Path(os.getenv("CRAWLER_QUEUE_PATH", str(DATA_DIR / "huey.sqlite3"))),
            interval_seconds=int(os.getenv("CRAWLER_INTERVAL_SECONDS", "1800")),
            max_pages=int(os.getenv("CRAWLER_MAX_PAGES", "5")),
            retry_seconds=int(os.getenv("CRAWLER_RETRY_SECONDS", "300")),
        )
        if min(settings.interval_seconds, settings.max_pages, settings.retry_seconds) < 1:
            raise ValueError("Crawler interval, retry delay and page limit must be positive")
        return settings
