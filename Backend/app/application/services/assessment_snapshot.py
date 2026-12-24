from uuid import UUID

from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.errors import EntityNotFound


def versioned_snapshot(work: IUnitOfWork, quiz_id: UUID | None, poll_id: UUID | None) -> dict:
    kind, identity = ("quiz", quiz_id) if quiz_id else ("poll", poll_id)
    existing = work.assessment_versions.get(kind, identity)
    if existing is not None:
        return existing
    snapshot = capture_assessment(work, quiz_id, poll_id)
    number = work.assessment_versions.record(kind, identity, snapshot)
    return {**snapshot, "version_number": number}


def capture_assessment(work: IUnitOfWork, quiz_id: UUID | None, poll_id: UUID | None) -> dict:
    if quiz_id is not None:
        target = work.quizzes.get(quiz_id)
        questions = work.questions.list_for_quiz(quiz_id)
    else:
        target = work.polls.get(poll_id)
        questions = work.poll_questions.list_for_poll(poll_id)
    if target is None:
        raise EntityNotFound(quiz_id or poll_id)
    details = work.draft_publications.questions(quiz_id, poll_id)
    publication = work.draft_publications.find_target("quiz" if quiz_id else "poll", quiz_id or poll_id)
    adaptation = publication.payload.get("adaptation") if publication else None
    return {
        "title": target.title,
        "source_url": work.draft_publications.source_url(quiz_id, poll_id),
        **({"adaptation": adaptation} if adaptation else {}),
        **({"photo_collection": True} if publication and publication.payload.get("photo_collection") else {}),
        **({"publication": {"draft_id": str(publication.draft_id), "version_id": str(publication.version_id)}}
           if publication else {}),
        "questions": [
            {"question_id": str(row.id), "text": row.text, "options": item.get("options", []),
             **{key: item[key] for key in ("correct_option_id", "explanation", "image",
                                           "evidence", "topic_source", "editor_authored", "difficulty") if item.get(key)}}
            for row in questions
            for item in (details.get(row.id, {}),)
        ],
    }
