from dataclasses import dataclass
from uuid import UUID

from app.application.Cqrs.AssessmentAttempt.Command.StartAssessmentAttempt import StartAssessmentAttempt
from app.application.Cqrs.AssessmentAttempt.Command.SubmitAssessmentAttempt import SubmitAssessmentAttempt
from app.application.Cqrs.AssessmentAttempt.Query.GetAssessmentAttempt import GetAssessmentAttempt
from app.application.Cqrs.AssessmentAttempt.Query.ListAssessmentAttempts import ListAssessmentAttempts
from app.application.ports.unit_of_work import IUnitOfWork
from app.application.services.assessment_results import save_result
from app.application.services.assessment_snapshot import versioned_snapshot
from app.domain.errors import EntityNotFound
from app.domain.entities.answers import AttemptAnswer
from app.domain.entities.assessment_attempt import AssessmentAttempt
from app.domain.entities.assessment_result import AssessmentResult


class AttemptUserNotFound(LookupError):
    pass


@dataclass(slots=True)
class AssessmentService:
    work: IUnitOfWork

    def _require_user(self, tx: IUnitOfWork, user_id: UUID) -> None:
        if not tx.users.exists(user_id):
            raise AttemptUserNotFound

    def start(
        self, user_id: UUID, quiz_id: UUID | None = None, poll_id: UUID | None = None
    ) -> AssessmentAttempt:
        with self.work.transaction() as tx:
            self._require_user(tx, user_id)
            return StartAssessmentAttempt(tx).execute_in_transaction(
                user_id, quiz_id, poll_id
            )

    def submit(self, attempt_id: UUID, user_id: UUID, answers: list[AttemptAnswer]) -> AssessmentAttempt:
        with self.work.transaction() as tx:
            self._require_user(tx, user_id)
            command = SubmitAssessmentAttempt(tx)
            return command.execute_in_transaction(attempt_id, user_id, answers)

    def get(self, attempt_id: UUID, user_id: UUID) -> AssessmentAttempt:
        with self.work.transaction() as tx:
            self._require_user(tx, user_id)
            return GetAssessmentAttempt(tx).execute_in_transaction(attempt_id, user_id)

    def options(self, attempt_id: UUID, user_id: UUID) -> dict[UUID, list[dict]]:
        return self.form(attempt_id, user_id)["options"]

    def images(self, attempt_id: UUID, user_id: UUID) -> dict[UUID, dict]:
        return self.form(attempt_id, user_id)["images"]

    def form(self, attempt_id: UUID, user_id: UUID) -> dict:
        with self.work.transaction() as tx:
            self._require_user(tx, user_id)
            attempt = GetAssessmentAttempt(tx).execute_in_transaction(attempt_id, user_id)
            tx.draft_publications.lock(attempt.quiz_id or attempt.poll_id, "quiz" if attempt.quiz_id else "poll")
            attempt = tx.attempts.get(attempt_id, user_id, lock=True)
            if attempt is None:
                raise EntityNotFound(attempt_id)
            snapshot = attempt.assessment_snapshot
            if snapshot is None:
                snapshot = versioned_snapshot(tx, attempt.quiz_id, attempt.poll_id)
                tx.attempts.pin_open(attempt.quiz_id, attempt.poll_id, snapshot)
            questions = snapshot["questions"]
            return {
                "title": snapshot["title"],
                "difficulty": (snapshot.get("adaptation_state") or {}).get("level"),
                "questions": [{"id": q["question_id"], "text": q["text"]} for q in questions],
                "options": {q["question_id"]: q["options"] for q in questions if q.get("options")},
                "images": {q["question_id"]: {field: image[field] for field in ("id", "author", "license", "license_url")}
                           for q in questions if (image := q.get("image"))},
            }

    def list(self, user_id: UUID) -> list[AssessmentAttempt]:
        with self.work.transaction() as tx:
            self._require_user(tx, user_id)
            return ListAssessmentAttempts(tx).execute_in_transaction(user_id)

    def result(self, attempt_id: UUID, user_id: UUID) -> AssessmentResult:
        with self.work.transaction() as tx:
            self._require_user(tx, user_id)
            return self._result(tx, attempt_id, user_id)

    def results(self, user_id: UUID) -> list[AssessmentResult]:
        with self.work.transaction() as tx:
            self._require_user(tx, user_id)
            attempts = ListAssessmentAttempts(tx).execute_in_transaction(user_id)
            results = [self._result(tx, attempt.id, user_id) for attempt in attempts if attempt.submitted_at]
            return sorted(results, key=lambda result: result.submitted_at, reverse=True)

    def _result(self, tx: IUnitOfWork, attempt_id: UUID, user_id: UUID) -> AssessmentResult:
        attempt = GetAssessmentAttempt(tx).execute_in_transaction(attempt_id, user_id)
        existing = tx.assessment_results.get(attempt.id)
        if existing is not None:
            return existing
        # Older submissions can be backfilled by their owner. Serialize concurrent reads.
        attempt = tx.attempts.get(attempt_id, user_id, lock=True)
        if attempt is None:
            raise EntityNotFound(attempt_id)
        return tx.assessment_results.get(attempt_id) or save_result(tx, attempt)
