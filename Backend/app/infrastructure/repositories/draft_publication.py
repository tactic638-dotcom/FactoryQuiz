from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.entities.published_draft import Kind, PublishedDraft
from app.domain.repositories.i_draft_publication_repository import IDraftPublicationRepository
from app.infrastructure.models.draft_publication import DraftPublicationModel


class DraftPublicationRepository(IDraftPublicationRepository):
    def __init__(self, session: Session):
        self.session = session

    def lock(self, version_id: UUID, kind: Kind) -> None:
        self.session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(
            f"draft-publication:{version_id}:{kind}", 0,
        ))))

    def find(self, version_id: UUID, kind: Kind) -> PublishedDraft | None:
        row = self.session.scalar(select(DraftPublicationModel).where(
            DraftPublicationModel.version_id == version_id, DraftPublicationModel.kind == kind,
        ))
        if row is None:
            return None
        return PublishedDraft(row.draft_id, row.version_id, kind, row.quiz_id or row.poll_id, row.payload)

    def add(self, publication: PublishedDraft) -> None:
        self.session.add(DraftPublicationModel(
            draft_id=publication.draft_id,
            version_id=publication.version_id,
            kind=publication.kind,
            quiz_id=publication.assessment_id if publication.kind == "quiz" else None,
            poll_id=publication.assessment_id if publication.kind == "poll" else None,
            payload=publication.payload,
        ))

    def find_target(self, kind: Kind, assessment_id: UUID) -> PublishedDraft | None:
        target = DraftPublicationModel.quiz_id if kind == "quiz" else DraftPublicationModel.poll_id
        row = self.session.scalar(select(DraftPublicationModel).where(target == assessment_id).with_for_update())
        if row is None:
            return None
        return PublishedDraft(row.draft_id, row.version_id, kind, assessment_id, row.payload)

    def update(self, publication: PublishedDraft) -> None:
        row = self.session.get(DraftPublicationModel, publication.draft_id)
        row.payload = publication.payload

    def options(self, quiz_id: UUID | None, poll_id: UUID | None) -> dict[UUID, list[dict]]:
        return {key: question["options"] for key, question in self.questions(quiz_id, poll_id).items()
                if question["options"]}

    def questions(self, quiz_id: UUID | None, poll_id: UUID | None) -> dict[UUID, dict]:
        payload = self._payload(quiz_id, poll_id)
        return {UUID(question["question_id"]): question for question in payload.get("questions", ())}

    def source_url(self, quiz_id: UUID | None, poll_id: UUID | None) -> str | None:
        return self._payload(quiz_id, poll_id).get("source_url")

    def _payload(self, quiz_id: UUID | None, poll_id: UUID | None) -> dict:
        condition = DraftPublicationModel.quiz_id == quiz_id if quiz_id is not None else DraftPublicationModel.poll_id == poll_id
        return self.session.scalar(select(DraftPublicationModel.payload).where(condition)) or {}
