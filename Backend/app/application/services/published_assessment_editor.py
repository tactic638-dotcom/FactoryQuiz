from dataclasses import dataclass
from uuid import UUID, uuid4

from app.application.ports.unit_of_work import IUnitOfWork
from app.application.services.assessment_projection import project_assessment
from app.application.services.assessment_snapshot import versioned_snapshot
from app.application.services.draft_publishing import require_admin
from app.application.services.draft_schemas import AdaptationSettings, DraftQuestion, Option, QuestionText, ShortText
from app.domain.entities.adaptation import Difficulty
from app.domain.entities.published_draft import Kind
from app.domain.errors import EntityNotFound, InvalidEntity
from pydantic import BaseModel, Field, ValidationError


class EditQuestion(BaseModel):
    question_id: UUID | None = None
    text: QuestionText
    options: list[Option]
    correct_option_id: str | None = None
    explanation: QuestionText | None = None
    difficulty: Difficulty | None = None


class PublishedEdit(BaseModel):
    title: ShortText
    questions: list[EditQuestion] = Field(min_length=1, max_length=30)
    adaptation: AdaptationSettings | None = None


@dataclass(slots=True)
class PublishedAssessmentEditor:
    work: IUnitOfWork

    def versions(self, kind: Kind, assessment_id: UUID, actor_id: UUID) -> list[dict]:
        with self.work.transaction() as tx:
            require_admin(tx, actor_id)
            tx.draft_publications.lock(assessment_id, kind)
            quiz_id, poll_id = (assessment_id, None) if kind == "quiz" else (None, assessment_id)
            versioned_snapshot(tx, quiz_id, poll_id)
            return tx.assessment_versions.list(kind, assessment_id)

    def execute(
        self, kind: Kind, assessment_id: UUID, actor_id: UUID,
        data: PublishedEdit | None = None, *, restore_number: int | None = None,
    ) -> dict:
        with self.work.transaction() as tx:
            require_admin(tx, actor_id)
            assessments = tx.quizzes if kind == "quiz" else tx.polls
            tx.draft_publications.lock(assessment_id, kind)
            publication = tx.draft_publications.find_target(kind, assessment_id)
            entity = assessments.get(assessment_id)
            if entity is None:
                raise EntityNotFound(assessment_id)
            quiz_id, poll_id = (assessment_id, None) if kind == "quiz" else (None, assessment_id)
            current = versioned_snapshot(tx, quiz_id, poll_id)
            if data is None and restore_number is None:
                return current

            if restore_number is not None:
                selected = tx.assessment_versions.get(kind, assessment_id, restore_number)
                if selected is None:
                    raise EntityNotFound(restore_number)
                if restore_number >= current["version_number"]:
                    raise InvalidEntity("Choose an earlier version to restore")
                snapshot = {key: value for key, value in selected.items() if key != "version_number"}
            else:
                snapshot = self._edited_snapshot(kind, current, data)
            if publication and not snapshot.get("publication"):
                snapshot["publication"] = {
                    "draft_id": str(publication.draft_id), "version_id": str(publication.version_id),
                }

            tx.attempts.pin_open(quiz_id, poll_id, current)
            number = tx.assessment_versions.record(
                kind, assessment_id, snapshot,
                event_type="assessment_restored" if restore_number else "assessment_edited",
                actor_id=actor_id, restored_from=restore_number,
            )

            # The event is the authoritative revision. Write the catalog projection atomically.
            revision = tx.assessment_versions.get(kind, assessment_id, number)
            project_assessment(tx, kind, assessment_id, revision)
            return revision

    @staticmethod
    def _edited_snapshot(kind: Kind, current: dict, data: PublishedEdit) -> dict:
        settings = (data.adaptation if "adaptation" in data.model_fields_set else
                    AdaptationSettings.model_validate(current["adaptation"]) if current.get("adaptation") else None)
        if settings and current.get("photo_collection"):
            raise InvalidEntity("A photo collection uses every selected photograph")
        if settings and (kind != "quiz" or settings.question_limit > len(data.questions)
                         or any(not q.options for q in data.questions)):
            raise InvalidEntity("Adaptation requires enough multiple-choice quiz questions")
        originals = {UUID(q["question_id"]): q for q in current["questions"]}
        if current.get("photo_collection") and {q.question_id for q in data.questions} != set(originals):
            raise InvalidEntity("Keep one question for every selected photograph")
        retained = set()
        changed = []
        for edited in data.questions:
            fields = edited.model_dump(exclude={"question_id"}, exclude_none=True)
            if edited.options or current.get("source_url"):
                try:
                    DraftQuestion.model_validate(fields)
                except ValidationError as error:
                    raise InvalidEntity(error.errors()[0]["msg"]) from error
                if (edited.correct_option_id is not None) != (kind == "quiz"):
                    raise InvalidEntity("Quizzes require one correct option; polls have none")
            elif edited.correct_option_id is not None:
                raise InvalidEntity("A correct option requires answer choices")
            if edited.question_id is None:
                question_id, original = uuid4(), {"editor_authored": True}
            else:
                question_id = edited.question_id
                if question_id not in originals or question_id in retained:
                    raise InvalidEntity("Question must belong to this assessment and appear once")
                retained.add(question_id)
                original = {key: value for key, value in originals[question_id].items()
                            if key not in {"correct_option_id", "explanation"}}
            changed.append({**original, **fields, "question_id": str(question_id)})
        changed.sort(key=lambda question: question["question_id"])
        return {**{key: value for key, value in current.items() if key not in {"version_number", "adaptation"}},
                "title": data.title, "questions": changed,
                **({"adaptation": settings.model_dump()} if settings else {})}
