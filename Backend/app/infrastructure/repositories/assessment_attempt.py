from uuid import UUID, uuid4

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.domain.entities.answers import Answers, AttemptAnswer
from app.domain.entities.assessment_attempt import AssessmentAttempt
from app.domain.errors import EntityConflict, EntityNotFound, InvalidEntity
from app.domain.repositories.i_assessment_attempt_repository import IAssessmentAttemptRepository
from app.infrastructure.models import AnswersModel, AssessmentAttemptModel, AttemptAnswerModel


class AssessmentAttemptRepository(IAssessmentAttemptRepository):
    def __init__(self, session: Session):
        self.session = session

    def _row(self, attempt_id: UUID, user_id: UUID, lock: bool = False) -> AssessmentAttemptModel | None:
        statement = select(AssessmentAttemptModel).where(
            AssessmentAttemptModel.id == attempt_id,
            AssessmentAttemptModel.user_id == user_id,
        )
        if lock:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return self.session.scalar(statement)

    def _entity(self, row: AssessmentAttemptModel) -> AssessmentAttempt:
        answer_set = None
        if row.answer_set is not None:
            entries = tuple(sorted(
                (
                    AttemptAnswer(answer.question_id or answer.poll_question_id, answer.value)
                    for answer in row.answer_set.entries
                ),
                key=lambda answer: answer.question_id,
            ))
            answer_set = Answers(row.id, entries)
        return AssessmentAttempt(row.id, row.user_id, row.quiz_id, row.poll_id, answer_set,
                                 row.submitted_at, row.assessment_snapshot)

    def add(self, attempt: AssessmentAttempt) -> None:
        if attempt.submitted_at is not None or attempt.answer_set is not None:
            raise InvalidEntity("New attempts must be drafts")
        self.session.add(AssessmentAttemptModel(
            id=attempt.id, user_id=attempt.user_id, quiz_id=attempt.quiz_id, poll_id=attempt.poll_id,
            assessment_snapshot=attempt.assessment_snapshot,
        ))
        self.session.flush()

    def pin_open(self, quiz_id: UUID | None, poll_id: UUID | None, snapshot: dict) -> None:
        target = AssessmentAttemptModel.quiz_id == quiz_id if quiz_id else AssessmentAttemptModel.poll_id == poll_id
        self.session.execute(update(AssessmentAttemptModel).where(
            target, AssessmentAttemptModel.submitted_at.is_(None), AssessmentAttemptModel.assessment_snapshot.is_(None),
        ).values(assessment_snapshot=snapshot))

    def get(self, attempt_id: UUID, user_id: UUID, *, lock: bool = False) -> AssessmentAttempt | None:
        row = self._row(attempt_id, user_id, lock)
        return self._entity(row) if row is not None else None

    def list_for_user(
        self, user_id: UUID, *, offset: int = 0, limit: int | None = None
    ) -> list[AssessmentAttempt]:
        if offset < 0 or (limit is not None and limit < 0):
            raise ValueError("Pagination values must be non-negative")
        statement = (
            select(AssessmentAttemptModel)
            .where(AssessmentAttemptModel.user_id == user_id)
            .order_by(AssessmentAttemptModel.id)
            .offset(offset)
            .limit(limit)
        )
        return [self._entity(row) for row in self.session.scalars(statement)]

    def count_for_user(self, user_id: UUID) -> int:
        statement = select(func.count()).select_from(AssessmentAttemptModel).where(
            AssessmentAttemptModel.user_id == user_id
        )
        return self.session.execute(statement).scalar_one()

    def delete_draft(self, attempt_id: UUID, user_id: UUID) -> bool:
        statement = delete(AssessmentAttemptModel).where(
            AssessmentAttemptModel.id == attempt_id,
            AssessmentAttemptModel.user_id == user_id,
            AssessmentAttemptModel.submitted_at.is_(None),
        ).returning(AssessmentAttemptModel.id)
        return self.session.scalar(statement) is not None

    def submit(self, attempt: AssessmentAttempt) -> None:
        row = self._row(attempt.id, attempt.user_id, lock=True)
        if row is None:
            raise EntityNotFound(attempt.id)
        if row.submitted_at is not None:
            raise EntityConflict("Attempt has already been submitted")
        if attempt.submitted_at is None or (row.quiz_id, row.poll_id) != (attempt.quiz_id, attempt.poll_id):
            raise InvalidEntity("Submission must preserve the attempt target and set the submission date")
        if attempt.answer_set is None or attempt.answer_set.assessment_attempt_id != attempt.id:
            raise InvalidEntity("Submission requires an answer set for this attempt")
        row.submitted_at = attempt.submitted_at
        row.assessment_snapshot = attempt.assessment_snapshot
        entries = [
            AttemptAnswerModel(
                id=uuid4(),
                question_id=answer.question_id if attempt.quiz_id else None,
                poll_question_id=answer.question_id if attempt.poll_id else None,
                value=answer.value,
            )
            for answer in attempt.answers
        ]
        row.answer_set = AnswersModel(attempt_id=row.id, entries=entries)
        self.session.flush()
