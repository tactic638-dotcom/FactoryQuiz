from dataclasses import asdict
from uuid import UUID

from sqlalchemy.orm import Session

from app.domain.entities.assessment_result import AssessmentResult, ResultAnswer
from app.domain.repositories.i_assessment_result_repository import IAssessmentResultRepository
from app.infrastructure.models.assessment_result import AssessmentResultModel


class AssessmentResultRepository(IAssessmentResultRepository):
    def __init__(self, session: Session):
        self.session = session

    def add(self, result: AssessmentResult) -> None:
        self.session.add(AssessmentResultModel(
            attempt_id=result.attempt_id, title=result.title, kind=result.kind,
            submitted_at=result.submitted_at, answers=[asdict(answer) for answer in result.answers],
            version_number=result.version_number,
        ))

    def get(self, attempt_id: UUID) -> AssessmentResult | None:
        row = self.session.get(AssessmentResultModel, attempt_id)
        if row is None:
            return None
        return AssessmentResult(
            row.attempt_id, row.title, row.kind, row.submitted_at,
            tuple(ResultAnswer(**{**answer, "sources": tuple(answer.get("sources", ()))})
                  for answer in row.answers),
            row.version_number,
        )
