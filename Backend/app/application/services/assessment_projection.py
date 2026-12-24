from dataclasses import replace
from uuid import NAMESPACE_URL, UUID, uuid5

from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Poll, PollQuestion, Question, Quiz
from app.domain.entities.published_draft import Kind, PublishedDraft
from app.domain.errors import InvalidEntity


def project_assessment(work: IUnitOfWork, kind: Kind, assessment_id: UUID, revision: dict) -> None:
    assessments, questions = (work.quizzes, work.questions) if kind == "quiz" else (work.polls, work.poll_questions)
    assessment_type, question_type = (Quiz, Question) if kind == "quiz" else (Poll, PollQuestion)
    existing = assessments.get(assessment_id)
    if existing is None:
        assessments.add(assessment_type(assessment_id, revision["title"]))
    elif existing.title != revision["title"]:
        assessments.update(replace(existing, title=revision["title"]))

    active = (work.questions.list_for_quiz(assessment_id) if kind == "quiz"
              else work.poll_questions.list_for_poll(assessment_id))
    active_ids = {row.id for row in active}
    revised_ids = set()
    for item in revision["questions"]:
        question_id = UUID(item["question_id"])
        if question_id in revised_ids:
            raise InvalidEntity("Duplicate question ID in the assessment event")
        revised_ids.add(question_id)
        question = questions.get(question_id)
        if question is None:
            questions.add(question_type(question_id, assessment_id, item["text"]))
        else:
            owner = question.quiz_id if kind == "quiz" else question.poll_id
            if owner != assessment_id:
                raise InvalidEntity("Question belongs to another assessment")
            if question.text != item["text"]:
                questions.update(replace(question, text=item["text"]))
            if question_id not in active_ids:
                questions.set_archived(question_id, False)
    for question_id in active_ids - revised_ids:
        questions.set_archived(question_id, True)

    publication = work.draft_publications.find_target(kind, assessment_id)
    payload = {key: revision[key] for key in ("title", "source_url", "questions", "adaptation", "photo_collection")
               if key in revision}
    if publication:
        if publication.payload != payload:
            work.draft_publications.update(replace(publication, payload=payload))
    elif revision.get("publication") or revision.get("source_url") or any(q.get("options") for q in revision["questions"]):
        identity = revision.get("publication") or {}
        draft_id = UUID(identity["draft_id"]) if "draft_id" in identity else uuid5(NAMESPACE_URL, f"factoryquiz:{kind}:{assessment_id}:draft")
        version_id = UUID(identity["version_id"]) if "version_id" in identity else uuid5(NAMESPACE_URL, f"factoryquiz:{kind}:{assessment_id}:source")
        work.draft_publications.add(PublishedDraft(draft_id, version_id, kind, assessment_id, payload))


def replay_assessment(work: IUnitOfWork, kind: Kind, assessment_id: UUID) -> int:
    work.draft_publications.lock(assessment_id, kind)
    events = work.assessment_versions.list(kind, assessment_id)
    if not events:
        raise InvalidEntity("Assessment has no events to replay")
    # Each event carries complete replacement state. Folding the ordered stream
    # yields the last state, without writing intermediate catalog projections.
    if [event["number"] for event in reversed(events)] != list(range(1, len(events) + 1)):
        raise InvalidEntity("Assessment event stream has a gap")
    latest = events[0]
    project_assessment(work, kind, assessment_id, latest)
    return latest["number"]
