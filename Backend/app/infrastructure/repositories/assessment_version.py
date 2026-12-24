from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.entities.published_draft import Kind
from app.domain.repositories.i_assessment_version_repository import IAssessmentVersionRepository
from app.infrastructure.models import AssessmentVersionModel


class AssessmentVersionRepository(IAssessmentVersionRepository):
    def __init__(self, session: Session):
        self.session = session

    def _query(self, kind: Kind, assessment_id: UUID):
        return select(AssessmentVersionModel).where(
            AssessmentVersionModel.assessment_id == assessment_id,
            AssessmentVersionModel.kind == kind,
        ).order_by(AssessmentVersionModel.number.desc())

    def record(
        self, kind: Kind, assessment_id: UUID, snapshot: dict, *,
        event_type: str = "assessment_initialized", actor_id: UUID | None = None,
        restored_from: int | None = None,
    ) -> int:
        # The caller holds the same transaction lock used by the assessment editor.
        latest = self.session.scalar(self._query(kind, assessment_id).limit(1))
        if latest and latest.snapshot == snapshot and restored_from is None:
            return latest.number
        number = latest.number + 1 if latest else 1
        self.session.add(AssessmentVersionModel(
            kind=kind, assessment_id=assessment_id, number=number, snapshot=snapshot,
            event_type=event_type, actor_id=actor_id, restored_from=restored_from,
        ))
        self.session.flush()
        return number

    def get(self, kind: Kind, assessment_id: UUID, number: int | None = None) -> dict | None:
        query = self._query(kind, assessment_id)
        if number is not None:
            query = query.where(AssessmentVersionModel.number == number)
        row = self.session.scalar(query.limit(1))
        return {"version_number": row.number, **row.snapshot} if row else None

    def list(self, kind: Kind, assessment_id: UUID) -> list[dict]:
        return [{"number": row.number, "created_at": row.created_at, "event_type": row.event_type,
                 "actor_id": row.actor_id, "restored_from": row.restored_from, **row.snapshot}
                for row in self.session.scalars(self._query(kind, assessment_id))]
