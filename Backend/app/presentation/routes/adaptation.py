from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import BaseModel, StringConstraints

from app.application.services.adaptation import topic_key
from app.domain.entities.adaptation import LEVELS, WINDOW
from app.presentation.security import CurrentUser

router = APIRouter(prefix="/adaptation", tags=["adaptation"])


class ResetTopic(BaseModel):
    topic: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


@router.get("")
def list_profiles(request: Request, user: CurrentUser) -> list[dict]:
    work = request.app.state.db.unit_of_work()
    with work.transaction():
        return [{"topic": topic, "level": LEVELS[profile.level],
                 "answers": len(profile.answers), "window": WINDOW}
                for topic, profile in work.adaptation.list(user.id).items()]


@router.post("/reset")
def reset_profile(body: ResetTopic, request: Request, user: CurrentUser) -> dict:
    topic = topic_key(body.topic)
    work = request.app.state.db.unit_of_work()
    with work.transaction():
        current = work.adaptation.list(user.id)
        if topic in current:
            profile = work.adaptation.get_for_update(user.id, topic)
            work.adaptation.save(user.id, topic, profile.reset())
    return {"topic": topic, "level": "medium", "answers": 0, "window": WINDOW}
