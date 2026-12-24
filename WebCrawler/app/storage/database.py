import os
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .models import Base


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_engine(os.environ["CRAWLER_DATABASE_URL"], pool_pre_ping=True)


def initialize() -> None:
    with get_engine().begin() as connection:
        Base.metadata.create_all(connection)
        connection.execute(text(
            "ALTER TABLE article_index "
            "ADD COLUMN IF NOT EXISTS views bigint, "
            "ADD COLUMN IF NOT EXISTS positive_votes bigint, "
            "ADD COLUMN IF NOT EXISTS popularity_measured_at timestamptz"
        ))


if __name__ == "__main__":
    engine = get_engine()
    try:
        initialize()
    finally:
        engine.dispose()
