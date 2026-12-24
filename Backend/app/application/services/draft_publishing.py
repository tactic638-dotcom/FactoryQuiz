from dataclasses import dataclass
from uuid import UUID

from app.application.Cqrs.Poll.Command.CreatePollCommand import CreatePollCommand
from app.application.Cqrs.PollQuestion.Command.CreatePollQuestionCommand import CreatePollQuestionCommand
from app.application.Cqrs.Question.Command.CreateQuestionCommand import CreateQuestionCommand
from app.application.Cqrs.Quiz.Command.CreateQuizCommand import CreateQuizCommand
from app.application.ports.unit_of_work import IUnitOfWork
from app.application.services.assessment_snapshot import versioned_snapshot
from app.application.services.access import has_admin_role
from app.application.services.assessment_authoring import AuthoringForbidden, AuthoringUserNotFound
from app.application.services.draft_schemas import DraftPayload, RemoteDraft
from app.domain.entities.published_draft import PublishedDraft
from app.domain.errors import InvalidEntity


def require_admin(tx: IUnitOfWork, actor_id: UUID) -> None:
    actor = tx.users.get(actor_id)
    if actor is None:
        raise AuthoringUserNotFound
    if not has_admin_role(tx.roles.get_many(actor.role_ids)):
        raise AuthoringForbidden


@dataclass(slots=True)
class DraftPublishingService:
    work: IUnitOfWork

    def authorize(self, actor_id: UUID) -> None:
        with self.work.transaction() as tx:
            require_admin(tx, actor_id)

    def publish(
        self, draft: RemoteDraft, *, actor_id: UUID | None = None, edited: DraftPayload | None = None,
    ) -> tuple[PublishedDraft, bool]:
        if actor_id is None and (draft.kind != "poll" or edited is not None):
            raise AuthoringForbidden
        with self.work.transaction() as tx:
            if actor_id is not None:
                require_admin(tx, actor_id)
            publications = tx.draft_publications
            publications.lock(draft.source_version_id, draft.kind)
            existing = publications.find(draft.source_version_id, draft.kind)
            if existing is not None:
                return existing, False
            if draft.status == "rejected":
                raise InvalidEntity("Rejected draft cannot be published")

            payload = edited or draft.payload
            if draft.payload.photo_collection and not payload.photo_reviewed:
                raise InvalidEntity("Подтвердите проверку ответов ко всем фотографиям")
            if draft.payload.photo_collection and payload.adaptation:
                raise InvalidEntity("A photo collection uses every selected photograph")
            if payload.adaptation and (draft.kind != "quiz" or payload.adaptation.question_limit > len(payload.questions)):
                raise InvalidEntity("Adaptation requires a quiz with enough questions")
            if len(payload.questions) != len(draft.payload.questions):
                raise InvalidEntity("Edit the existing questions before publication")
            for question in payload.questions:
                if (question.correct_option_id is not None) != (draft.kind == "quiz"):
                    raise InvalidEntity("Quiz questions require a correct option; polls cannot have one")

            if draft.kind == "quiz":
                assessment = CreateQuizCommand(tx).execute_in_transaction(payload.title)
                command = CreateQuestionCommand(tx)
            else:
                assessment = CreatePollCommand(tx).execute_in_transaction(payload.title)
                command = CreatePollQuestionCommand(tx)

            items = []
            for question, original in zip(payload.questions, draft.payload.questions, strict=True):
                entity = command.execute_in_transaction(assessment.id, question.text)
                row = question.model_dump(mode="json")
                row["question_id"] = str(entity.id)
                row["evidence"] = [item.model_dump(mode="json") for item in original.evidence]
                if original.image:
                    image = original.image.model_dump(mode="json")
                    image["caption"] = original.image.caption or original.explanation
                    row["image"] = image
                row["topic_source"] = (
                    original.topic_source.model_dump(mode="json") if original.topic_source
                    else {"title": draft.source_title, "url": str(draft.source_url)}
                    if draft.kind == "poll" else None
                )
                items.append(row)
            result = PublishedDraft(
                draft.id, draft.source_version_id, draft.kind, assessment.id,
                {"title": payload.title, "source_url": str(draft.source_url), "questions": items,
                 **({"photo_collection": True} if draft.payload.photo_collection else {}),
                 **({"adaptation": payload.adaptation.model_dump()} if payload.adaptation else {})},
            )
            publications.add(result)
            versioned_snapshot(tx, assessment.id if draft.kind == "quiz" else None,
                               assessment.id if draft.kind == "poll" else None)
            return result, True
