from dataclasses import dataclass
from uuid import UUID

from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities.assessment_attempt import AssessmentAttempt


@dataclass(slots=True)
class ListAssessmentAttempts:
    work: IUnitOfWork

    def execute(self, user_id: UUID) -> list[AssessmentAttempt]:
        with self.work.transaction():
            return self.execute_in_transaction(user_id)

    def execute_in_transaction(self, user_id: UUID) -> list[AssessmentAttempt]:
        return self.work.attempts.list_for_user(user_id)
