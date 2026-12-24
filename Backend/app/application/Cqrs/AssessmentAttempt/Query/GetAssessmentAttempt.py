from dataclasses import dataclass
from uuid import UUID

from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities.assessment_attempt import AssessmentAttempt
from app.domain.errors import EntityNotFound


@dataclass(slots=True)
class GetAssessmentAttempt:
    work: IUnitOfWork

    def execute(self, attempt_id: UUID, user_id: UUID) -> AssessmentAttempt:
        with self.work.transaction():
            return self.execute_in_transaction(attempt_id, user_id)

    def execute_in_transaction(self, attempt_id: UUID, user_id: UUID) -> AssessmentAttempt:
        attempt = self.work.attempts.get(attempt_id, user_id)
        if attempt is None:
            raise EntityNotFound(attempt_id)
        return attempt
