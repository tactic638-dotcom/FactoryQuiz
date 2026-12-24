from uuid import UUID

from pydantic import BaseModel, ConfigDict


class RequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class QuizBody(RequestBody):
    title: str


class QuestionBody(RequestBody):
    quiz_id: UUID
    text: str


class PollBody(RequestBody):
    title: str


class PollQuestionBody(RequestBody):
    poll_id: UUID
    text: str


class UserBody(RequestBody):
    username: str
    role_ids: frozenset[UUID] = frozenset()
    permission_ids: frozenset[UUID] = frozenset()


class RoleBody(RequestBody):
    name: str
    permission_ids: frozenset[UUID] = frozenset()


class PermissionBody(RequestBody):
    code: str
