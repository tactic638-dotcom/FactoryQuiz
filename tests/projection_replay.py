import argparse
from copy import deepcopy
from uuid import UUID

from sqlalchemy import select

from app.application.services.assessment_projection import replay_assessment
from app.infrastructure.db_context import DbContext
from app.infrastructure.models import AssessmentAttemptModel, AssessmentResultModel, DraftPublicationModel


def verify(db, kind, assessment_id):
    work = db.unit_of_work()

    def state():
        session = work.session
        target = AssessmentAttemptModel.quiz_id if kind == "quiz" else AssessmentAttemptModel.poll_id
        rows = session.scalars(select(AssessmentResultModel).join(AssessmentAttemptModel)
                               .where(target == assessment_id).order_by(AssessmentResultModel.attempt_id))
        history = [(r.attempt_id, r.title, r.submitted_at, r.version_number, deepcopy(r.answers)) for r in rows]
        return work.assessment_versions.list(kind, assessment_id), history

    with work.transaction():
        events, history = state()
        assert len(events) >= 2 and history
        latest = events[0]
        assessments, questions = (work.quizzes, work.questions) if kind == "quiz" else (work.polls, work.poll_questions)
        model = assessments.model
        current = work.session.get(model, assessment_id)
        publication = work.draft_publications.find_target(kind, assessment_id)
        assert publication
        question_id = UUID(latest["questions"][0]["question_id"])
        work.session.get(questions.model, question_id).text = "Temporary projection drift"
        questions.set_archived(question_id, True)
        current.title = "Temporary projection drift"
        work.session.get(DraftPublicationModel, publication.draft_id).payload = {"title": "Temporary projection drift"}
        # All temporary changes and the replay occur inside one transaction.
        for _ in range(2):
            assert replay_assessment(work, kind, assessment_id) == latest["number"]
            assert assessments.get(assessment_id).title == latest["title"]
            active = (questions.list_for_quiz(assessment_id) if kind == "quiz"
                      else questions.list_for_poll(assessment_id))
            assert {str(q.id): q.text for q in active} == {
                q["question_id"]: q["text"] for q in latest["questions"]
            }
            projected = work.draft_publications.find_target(kind, assessment_id)
            assert projected.draft_id == publication.draft_id
            assert projected.payload["questions"] == latest["questions"]
            assert state() == (events, history)
        print(f"{kind} {assessment_id}: restored title, questions and options; "
              f"{len(events)} events and {len(history)} historical results unchanged")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("quiz", type=UUID)
    parser.add_argument("poll", type=UUID)
    args = parser.parse_args()
    db = DbContext.from_env()
    try:
        verify(db, "quiz", args.quiz)
        verify(db, "poll", args.poll)
    finally:
        db.close()
