from dataclasses import dataclass
from typing import Literal
from uuid import UUID

Kind = Literal["quiz", "poll"]


@dataclass(frozen=True)
class PublishedDraft:
    draft_id: UUID
    version_id: UUID
    kind: Kind
    assessment_id: UUID
    payload: dict
