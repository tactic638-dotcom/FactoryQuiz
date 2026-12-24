import sqlite3
import time
from contextlib import closing
from pathlib import Path


class CrawlLeases:
    def __init__(self, path: Path):
        self.path = path

    def initialize(self) -> None:
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS crawl_leases ("
                "task_key TEXT PRIMARY KEY, available_at REAL NOT NULL)"
            )

    def claim(self, key: str, duration: int) -> float | None:
        now = time.time()
        acquired_until = now + duration
        with closing(sqlite3.connect(self.path)) as conn, conn:
            result = conn.execute(
                "INSERT INTO crawl_leases VALUES (?, ?) "
                "ON CONFLICT(task_key) DO UPDATE SET available_at = excluded.available_at "
                "WHERE crawl_leases.available_at <= ?",
                (key, acquired_until, now),
            )
            return acquired_until if result.rowcount == 1 else None

    def defer(self, key: str, acquired_until: float, delay: int) -> float | None:
        available_at = time.time() + delay
        with closing(sqlite3.connect(self.path)) as conn, conn:
            result = conn.execute(
                "UPDATE crawl_leases SET available_at = ? WHERE task_key = ? AND available_at = ?",
                (available_at, key, acquired_until),
            )
            return available_at if result.rowcount == 1 else None

    def release(self, key: str, acquired_until: float) -> None:
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(
                "DELETE FROM crawl_leases WHERE task_key = ? AND available_at = ?", (key, acquired_until)
            )
