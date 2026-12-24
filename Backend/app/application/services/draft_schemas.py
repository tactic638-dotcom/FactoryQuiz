from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, model_validator

from app.domain.entities.published_draft import Kind
from app.domain.entities.adaptation import Difficulty

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
QuestionText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class Option(BaseModel):
    id: ShortText
    text: QuestionText


class Evidence(BaseModel):
    chunk_id: UUID
    chunk_url: str
    source_url: HttpUrl
    quote: str
    section_heading: str | None = None


class ImageReference(BaseModel):
    id: UUID
    author: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    license: ShortText
    license_url: HttpUrl
    source_url: HttpUrl
    caption: QuestionText | None = None


class TopicSource(BaseModel):
    title: str
    url: HttpUrl


class DraftQuestion(BaseModel):
    text: QuestionText
    options: Annotated[list[Option], Field(min_length=2, max_length=10)]
    correct_option_id: str | None = None
    explanation: QuestionText | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    image: ImageReference | None = None
    topic_source: TopicSource | None = None
    difficulty: Difficulty | None = None

    @model_validator(mode="after")
    def validate_options(self):
        option_ids = {option.id for option in self.options}
        if len(option_ids) != len(self.options) or len({o.text.casefold() for o in self.options}) != len(self.options):
            raise ValueError("Answer IDs and labels must be unique within a question")
        if self.correct_option_id is not None and self.correct_option_id not in option_ids:
            raise ValueError("Correct answer must refer to an option")
        return self


class AdaptationSettings(BaseModel):
    topic: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    question_limit: Annotated[int, Field(ge=1, le=30)]

    @model_validator(mode="after")
    def validate_topic_key(self):
        if len(" ".join(self.topic.split()).casefold()) > 160:
            raise ValueError("Normalized topic is too long")
        return self


class DraftPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: ShortText
    questions: Annotated[list[DraftQuestion], Field(min_length=1, max_length=30)]
    adaptation: AdaptationSettings | None = None
    photo_collection: bool = False
    photo_reviewed: bool = False


class RemoteDraft(BaseModel):
    id: UUID
    source_version_id: UUID
    source_title: str
    source_url: HttpUrl
    status: str
    kind: Kind
    payload: DraftPayload
