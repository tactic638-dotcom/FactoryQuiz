from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.generation.drafts import generate_payload
from app.generation.retrieved_quiz import retrieved_quiz
from app.models import ArticleChunk, Draft, SourceVersion
from app.schemas import DraftKind


class SourceVersionNotFound(LookupError):
    pass


def lock_source(session: Session, version_id: UUID) -> SourceVersion:
    source = session.get(SourceVersion, version_id, with_for_update=True)
    if source is None:
        raise SourceVersionNotFound(version_id)
    return source


def find_draft(session: Session, version_id: UUID, kind: DraftKind) -> Draft | None:
    return session.scalar(
        select(Draft)
        .where(Draft.source_version_id == version_id, Draft.kind == kind)
        .order_by(Draft.created_at.desc(), Draft.id.desc())
        .limit(1)
    )


def get_or_generate(
    session: Session, version_id: UUID, kind: DraftKind, question_count: int = 3
) -> tuple[Draft, bool]:
    source = lock_source(session, version_id)
    existing = find_draft(session, source.id, kind)
    if existing is not None:
        return existing, False

    if kind == "quiz" and source.source_id.startswith("habr-career:"):
        draft = Draft(source_version_id=source.id, kind=kind, status="draft",
                      payload=retrieved_quiz(session, source, question_count))
        session.add(draft)
        session.flush()
        return draft, True

    chunks = list(session.scalars(
        select(ArticleChunk)
        .where(ArticleChunk.source_version_id == source.id)
        .order_by(ArticleChunk.position)
    ))
    payload = generate_payload(source, chunks, kind, question_count)
    draft = Draft(source_version_id=source.id, kind=kind, status="draft", payload=payload)
    session.add(draft)
    session.flush()
    return draft, True
