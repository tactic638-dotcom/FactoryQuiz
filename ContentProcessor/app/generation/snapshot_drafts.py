import logging
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import engine
from app.generation.drafts import InsufficientEvidence
from app.generation.service import get_or_generate
from app.models import SnapshotProcessing

logger = logging.getLogger(__name__)


def generate_requested_drafts(snapshot_id: UUID) -> None:
    with Session(engine()) as session, session.begin():
        state = session.get(SnapshotProcessing, snapshot_id, with_for_update=True)
        if (
            state is None
            or state.source_version_id is None
            or not state.drafts_requested
            or state.drafts_finished_at is not None
        ):
            return
        try:
            get_or_generate(session, state.source_version_id, "quiz")
        except InsufficientEvidence as error:
            logger.warning("Quiz skipped for snapshot %s: %s", snapshot_id, error)
            state.quiz_generation_error = str(error)
        poll, _ = get_or_generate(session, state.source_version_id, "poll")
        poll_id = poll.id
        version_id = state.source_version_id
        state.drafts_finished_at = func.now()
        state.next_dispatch_at = None
    logger.info("Draft generation complete snapshot_id=%s version_id=%s poll_id=%s", snapshot_id, version_id, poll_id)
