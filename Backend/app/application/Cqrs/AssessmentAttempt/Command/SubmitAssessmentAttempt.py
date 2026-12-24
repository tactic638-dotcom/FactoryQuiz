from dataclasses import dataclass, replace
from datetime import datetime, timezone
from uuid import UUID

from app.application.Cqrs._validation import clean_text
from app.application.ports.unit_of_work import IUnitOfWork
from app.application.services.assessment_results import save_result
from app.application.services.adaptation import observe_result
from app.application.services.assessment_snapshot import versioned_snapshot
from app.domain.entities.answers import Answers, AttemptAnswer
from app.domain.entities.assessment_attempt import AssessmentAttempt
from app.domain.errors import EntityConflict, EntityNotFound, InvalidEntity


@dataclass(slots=True)
class SubmitAssessmentAttempt:
    work: IUnitOfWork

    def execute(
        self,
        attempt_id: UUID,
        user_id: UUID,
        answers: list[AttemptAnswer],
    ) -> AssessmentAttempt:
        with self.work.transaction():
            return self.execute_in_transaction(attempt_id, user_id, answers)

    def execute_in_transaction(
        self,
        attempt_id: UUID,
        user_id: UUID,
        answers: list[AttemptAnswer],
    ) -> AssessmentAttempt:
        attempt = self.work.attempts.get(attempt_id, user_id)
        if attempt is None:
            raise EntityNotFound(attempt_id)
        self.work.draft_publications.lock(attempt.quiz_id or attempt.poll_id, "quiz" if attempt.quiz_id else "poll")
        attempt = self.work.attempts.get(attempt_id, user_id, lock=True)
        if attempt is None:
            raise EntityNotFound(attempt_id)
        if attempt.submitted_at is not None:
            raise EntityConflict("Attempt has already been submitted")
        snapshot = attempt.assessment_snapshot or versioned_snapshot(self.work, attempt.quiz_id, attempt.poll_id)
        options = {UUID(q["question_id"]): q.get("options", []) for q in snapshot["questions"]}
        allowed = options.keys()
        seen: set[UUID] = set()
        normalized = []
        for answer in answers:
            if answer.question_id not in allowed or answer.question_id in seen:
                raise InvalidEntity("Each answer must refer to a distinct question from this attempt")
            seen.add(answer.question_id)
            value = clean_text(answer.value, 4000)
            if options[answer.question_id] and value not in {
                option["id"] for option in options[answer.question_id]
            }:
                raise InvalidEntity("Selected option does not belong to this question")
            normalized.append(AttemptAnswer(answer.question_id, value))
        if not seen or seen != allowed:
            raise InvalidEntity("Answer each question before submitting")
        result = replace(
            attempt,
            answer_set=Answers(attempt.id, tuple(sorted(normalized, key=lambda answer: answer.question_id))),
            submitted_at=datetime.now(timezone.utc),
            assessment_snapshot=snapshot,
        )
        self.work.attempts.submit(result)
        report = save_result(self.work, result)
        observe_result(self.work, result, report)
        return result
