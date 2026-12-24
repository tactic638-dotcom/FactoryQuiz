from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, FiniteFloat, HttpUrl, AfterValidator, StringConstraints

from app.models import EMBEDDING_DIMENSIONS

label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
body_text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]
def validate_dimensions(values: list[float]) -> list[float]:
    if len(values) not in {384, EMBEDDING_DIMENSIONS}:
        raise ValueError("Embedding must have 384 or 1536 dimensions")
    return values


Embedding = Annotated[
    list[Annotated[FiniteFloat, Field(ge=-1e30, le=1e30)]],
    Field(min_length=384, max_length=EMBEDDING_DIMENSIONS),
    AfterValidator(validate_dimensions),
]
DraftKind = Literal["quiz", "poll"]
DraftStatus = Literal["draft", "approved", "rejected"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChunkInput(Input):
    text: body_text
    embedding: Embedding


class SourceInput(Input):
    source_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    version: label
    url: HttpUrl
    title: body_text
    published_at: AwareDatetime
    embedding_model: label
    chunks: Annotated[list[ChunkInput], Field(min_length=1, max_length=200)]


class SourceOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_id: str
    version: str
    url: str
    title: str
    published_at: datetime


class SearchInput(Input):
    embedding_model: label
    embedding: Embedding
    source_version_id: UUID | None = None
    limit: Annotated[int, Field(ge=1, le=50)] = 10


class SearchHit(BaseModel):
    id: UUID
    source_version_id: UUID
    position: int
    text: str
    distance: float


class DraftInput(Input):
    source_version_id: UUID
    kind: DraftKind
    payload: Annotated[dict[str, Any], Field(min_length=1)]


class GenerateDraftInput(Input):
    source_version_id: UUID
    kind: DraftKind
    question_count: Annotated[int, Field(ge=1, le=5)] = 3


class ChunkOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_version_id: UUID
    position: int
    text: str
    section_index: int | None = None
    section_heading: str | None = None
    section_index: int | None = None
    section_heading: str | None = None


class DraftStatusInput(Input):
    status: DraftStatus


class DraftOutput(DraftInput):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: DraftStatus
    created_at: datetime
