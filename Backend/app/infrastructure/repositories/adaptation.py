from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.domain.entities.adaptation import AdaptationProfile
from app.domain.repositories.i_adaptation_repository import IAdaptationRepository
from app.infrastructure.models import AdaptationProfileModel


class AdaptationRepository(IAdaptationRepository):
    def __init__(self, session: Session):
        self.session = session

    def get_for_update(self, user_id: UUID, topic: str) -> AdaptationProfile:
        self.session.execute(insert(AdaptationProfileModel).values(
            user_id=user_id, topic=topic, level=1, generation=0, answers=[],
        ).on_conflict_do_nothing())
        row = self.session.get(AdaptationProfileModel, (user_id, topic), with_for_update=True)
        return AdaptationProfile(row.level, row.generation, tuple(row.answers))

    def save(self, user_id: UUID, topic: str, profile: AdaptationProfile) -> None:
        row = self.session.get(AdaptationProfileModel, (user_id, topic))
        row.level, row.generation, row.answers = profile.level, profile.generation, list(profile.answers)

    def list(self, user_id: UUID) -> dict[str, AdaptationProfile]:
        rows = self.session.scalars(select(AdaptationProfileModel)
                                    .where(AdaptationProfileModel.user_id == user_id)
                                    .order_by(AdaptationProfileModel.topic))
        return {row.topic: AdaptationProfile(row.level, row.generation, tuple(row.answers)) for row in rows}
