from uuid import UUID

from sqlalchemy import func, select

from app.domain.entities import Question
from app.domain.repositories import IQuestionRepository
from app.infrastructure.models import QuestionModel
from app.infrastructure.repositories.base import SqlAlchemyRepository


class QuestionRepository(SqlAlchemyRepository[Question, QuestionModel], IQuestionRepository):
    entity = Question
    model = QuestionModel

    def list_for_quiz(
        self, quiz_id: UUID, *, offset: int = 0, limit: int | None = None
    ) -> list[Question]:
        if offset < 0 or (limit is not None and limit < 0):
            raise ValueError("Pagination values must be non-negative")
        statement = (
            select(QuestionModel)
            .where(QuestionModel.quiz_id == quiz_id, QuestionModel.archived.is_(False))
            .order_by(QuestionModel.id)
            .offset(offset)
            .limit(limit)
        )
        return [self._to_entity(row) for row in self.session.scalars(statement)]

    def count_for_quiz(self, quiz_id: UUID) -> int:
        statement = select(func.count()).select_from(QuestionModel).where(
            QuestionModel.quiz_id == quiz_id, QuestionModel.archived.is_(False)
        )
        return self.session.execute(statement).scalar_one()

    def set_archived(self, entity_id: UUID, archived: bool) -> None:
        row = self.session.get(QuestionModel, entity_id)
        row.archived = archived
