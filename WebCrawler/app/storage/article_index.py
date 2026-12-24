from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from .models import ArticleIndex


class ArticleIndexRepository:
    def __init__(self, sessions: sessionmaker[Session]):
        self.sessions = sessions

    def get_key(self, article_id: int) -> str | None:
        with self.sessions() as session:
            record = session.get(ArticleIndex, article_id)
            return record.object_key if record is not None else None

    def list_keys(self, after_id: int, limit: int) -> list[tuple[int, str]]:
        statement = (
            select(ArticleIndex.id, ArticleIndex.object_key)
            .where(ArticleIndex.id > after_id)
            .order_by(ArticleIndex.id)
            .limit(limit)
        )
        with self.sessions() as session:
            return [(row.id, row.object_key) for row in session.execute(statement)]

    def known_ids(self, article_ids: list[int]) -> set[int]:
        if not article_ids:
            return set()
        statement = select(ArticleIndex.id).where(ArticleIndex.id.in_(article_ids))
        with self.sessions() as session:
            return set(session.scalars(statement))

    def popular(self, sort_by: Literal["views", "positive_votes"], limit: int) -> list[ArticleIndex]:
        primary, secondary = (
            (ArticleIndex.views, ArticleIndex.positive_votes) if sort_by == "views"
            else (ArticleIndex.positive_votes, ArticleIndex.views)
        )
        statement = (
            select(ArticleIndex)
            .where(primary.is_not(None))
            .order_by(primary.desc(), secondary.desc().nulls_last(), ArticleIndex.id.desc())
            .limit(limit)
        )
        with self.sessions() as session:
            return list(session.scalars(statement))

    def add(
        self, article_id: int, object_key: str, views: int | None, positive_votes: int | None
    ) -> None:
        statement = insert(ArticleIndex).values(
            id=article_id,
            object_key=object_key,
            views=views,
            positive_votes=positive_votes,
            popularity_measured_at=func.now() if views is not None or positive_votes is not None else None,
        )
        with self.sessions.begin() as session:
            session.execute(statement.on_conflict_do_nothing(index_elements=[ArticleIndex.id]))
