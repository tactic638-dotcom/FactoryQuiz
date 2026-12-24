from dataclasses import dataclass
from uuid import UUID, uuid4

from app.application.services.assessment_snapshot import versioned_snapshot
from app.application.services.adaptation import adapt_snapshot
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities.assessment_attempt import AssessmentAttempt
from app.domain.errors import InvalidEntity


@dataclass(slots=True)
class StartAssessmentAttempt:
    work: IUnitOfWork

    def execute(
        self,
        user_id: UUID,
        quiz_id: UUID | None = None,
        poll_id: UUID | None = None,
    ) -> AssessmentAttempt:
        with self.work.transaction():
            return self.execute_in_transaction(user_id, quiz_id, poll_id)

    def execute_in_transaction(
        self,
        user_id: UUID,
        quiz_id: UUID | None = None,
        poll_id: UUID | None = None,
    ) -> AssessmentAttempt:
        if (quiz_id is None) == (poll_id is None):
            raise InvalidEntity("Provide exactly one quiz_id or poll_id")
        self.work.draft_publications.lock(quiz_id or poll_id, "quiz" if quiz_id else "poll")
        snapshot = versioned_snapshot(self.work, quiz_id, poll_id)
        if quiz_id is not None:
            snapshot = adapt_snapshot(self.work, user_id, snapshot)
        attempt = AssessmentAttempt(uuid4(), user_id, quiz_id, poll_id, assessment_snapshot=snapshot)
        self.work.attempts.add(attempt)
        return attempt
