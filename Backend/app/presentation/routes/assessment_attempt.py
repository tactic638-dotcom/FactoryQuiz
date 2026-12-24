from datetime import datetime
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.domain.entities.answers import AttemptAnswer
from app.domain.entities.assessment_attempt import AssessmentAttempt
from app.domain.entities.assessment_result import AssessmentResult, ResultAnswer
from app.presentation.schemas import RequestBody
from app.presentation.security import AuthenticatedUserId
from app.presentation.services import Assessment

router = APIRouter(prefix="/attempts", tags=["attempts"])


class StartBody(RequestBody):
    quiz_id: UUID | None = None
    poll_id: UUID | None = None


class AnswerBody(RequestBody):
    question_id: UUID
    value: str


class SubmitBody(RequestBody):
    answers: list[AnswerBody]


class AttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    quiz_id: UUID | None
    poll_id: UUID | None
    answers: tuple[AttemptAnswer, ...]
    submitted_at: datetime | None


class ResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    attempt_id: UUID
    title: str
    kind: str
    submitted_at: datetime
    graded_count: int
    version_number: int | None
    correct_count: int
    answers: tuple[ResultAnswer, ...]


@router.post("", status_code=201, response_model=AttemptResponse)
def start(body: StartBody, user_id: AuthenticatedUserId, service: Assessment) -> AssessmentAttempt:
    return service.start(user_id, body.quiz_id, body.poll_id)


@router.get("", response_model=list[AttemptResponse])
def list_attempts(user_id: AuthenticatedUserId, service: Assessment) -> list[AssessmentAttempt]:
    return service.list(user_id)


@router.get("/results", response_model=list[ResultResponse])
def list_results(user_id: AuthenticatedUserId, service: Assessment) -> list[AssessmentResult]:
    return service.results(user_id)


@router.get("/{attempt_id}/result", response_model=ResultResponse)
def get_result(attempt_id: UUID, user_id: AuthenticatedUserId, service: Assessment) -> AssessmentResult:
    return service.result(attempt_id, user_id)


@router.get("/{attempt_id}", response_model=AttemptResponse)
def get_attempt(attempt_id: UUID, user_id: AuthenticatedUserId, service: Assessment) -> AssessmentAttempt:
    return service.get(attempt_id, user_id)


@router.get("/{attempt_id}/options")
def get_options(attempt_id: UUID, user_id: AuthenticatedUserId, service: Assessment) -> dict[UUID, list[dict]]:
    return service.options(attempt_id, user_id)


@router.get("/{attempt_id}/form")
def get_form(attempt_id: UUID, user_id: AuthenticatedUserId, service: Assessment) -> dict:
    return service.form(attempt_id, user_id)


@router.get("/{attempt_id}/images")
def get_images(attempt_id: UUID, user_id: AuthenticatedUserId, service: Assessment) -> dict[UUID, dict]:
    return service.images(attempt_id, user_id)


@router.post("/{attempt_id}/submit", response_model=AttemptResponse)
def submit(
    attempt_id: UUID, body: SubmitBody, user_id: AuthenticatedUserId, service: Assessment
) -> AssessmentAttempt:
    answers = [AttemptAnswer(answer.question_id, answer.value) for answer in body.answers]
    return service.submit(attempt_id, user_id, answers)
