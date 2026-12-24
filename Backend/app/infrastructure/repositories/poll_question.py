from uuid import UUID

from sqlalchemy import func, select

from app.domain.entities import PollQuestion
from app.domain.repositories import IPollQuestionRepository
from app.infrastructure.models import PollQuestionModel
from app.infrastructure.repositories.base import SqlAlchemyRepository


class PollQuestionRepository(SqlAlchemyRepository[PollQuestion, PollQuestionModel], IPollQuestionRepository):
    entity = PollQuestion
    model = PollQuestionModel

    def list_for_poll(
        self, poll_id: UUID, *, offset: int = 0, limit: int | None = None
    ) -> list[PollQuestion]:
        if offset < 0 or (limit is not None and limit < 0):
            raise ValueError("Pagination values must be non-negative")
        statement = (
            select(PollQuestionModel)
            .where(PollQuestionModel.poll_id == poll_id, PollQuestionModel.archived.is_(False))
            .order_by(PollQuestionModel.id)
            .offset(offset)
            .limit(limit)
        )
        return [self._to_entity(row) for row in self.session.scalars(statement)]

    def count_for_poll(self, poll_id: UUID) -> int:
        statement = select(func.count()).select_from(PollQuestionModel).where(
            PollQuestionModel.poll_id == poll_id, PollQuestionModel.archived.is_(False)
        )
        return self.session.execute(statement).scalar_one()

    def set_archived(self, entity_id: UUID, archived: bool) -> None:
        row = self.session.get(PollQuestionModel, entity_id)
        row.archived = archived
