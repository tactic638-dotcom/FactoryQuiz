from uuid import UUID

from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities.adaptation import LEVELS, RULE_VERSION, select_questions
from app.domain.entities.assessment_attempt import AssessmentAttempt
from app.domain.entities.assessment_result import AssessmentResult


def topic_key(topic: str) -> str:
    return " ".join(topic.split()).casefold()


def adapt_snapshot(work: IUnitOfWork, user_id: UUID, snapshot: dict) -> dict:
    settings = snapshot.get("adaptation")
    if not settings:
        return snapshot
    topic = topic_key(settings["topic"])
    profile = work.adaptation.get_for_update(user_id, topic)
    return {
        **snapshot,
        "questions": select_questions(snapshot["questions"], profile.level, settings["question_limit"]),
        "adaptation_state": {
            "topic": topic, "level": LEVELS[profile.level],
            "generation": profile.generation, "rule_version": RULE_VERSION,
        },
    }


def observe_result(work: IUnitOfWork, attempt: AssessmentAttempt, result: AssessmentResult) -> None:
    state = (attempt.assessment_snapshot or {}).get("adaptation_state")
    scores = tuple(answer.correct for answer in result.answers if answer.correct is not None)
    if attempt.quiz_id is None or not state or not scores:
        return
    topic = state["topic"]
    profile = work.adaptation.get_for_update(attempt.user_id, topic)
    work.adaptation.save(attempt.user_id, topic, profile.observe(scores, state["generation"]))
