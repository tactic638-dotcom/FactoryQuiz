from app.application.ports.unit_of_work import IUnitOfWork
from app.application.services.assessment_snapshot import capture_assessment
from app.domain.entities.assessment_attempt import AssessmentAttempt
from app.domain.entities.assessment_result import AssessmentResult, ResultAnswer
from app.domain.errors import EntityConflict
from uuid import UUID


def save_result(work: IUnitOfWork, attempt: AssessmentAttempt) -> AssessmentResult:
    if attempt.submitted_at is None:
        raise EntityConflict("Attempt has not been submitted")
    kind = "quiz" if attempt.quiz_id is not None else "poll"
    snapshot = attempt.assessment_snapshot or capture_assessment(work, attempt.quiz_id, attempt.poll_id)
    published = {UUID(q["question_id"]): q for q in snapshot["questions"]}
    source_url = snapshot.get("source_url")
    answers = []
    for answer in attempt.answers:
        item = published.get(answer.question_id, {})
        options = {option["id"]: option["text"] for option in item.get("options", ())}
        key = item.get("correct_option_id") if kind == "quiz" else None
        image = item.get("image")
        sources = tuple({"url": evidence["source_url"], "quote": evidence["quote"]}
                        for evidence in item.get("evidence", ()))
        if not sources and not image and not item.get("editor_authored"):
            topic = item.get("topic_source")
            if topic:
                sources = ({"url": topic["url"], "title": topic["title"]},)
            elif source_url:
                sources = ({"url": source_url},)
        answers.append(ResultAnswer(
            item.get("text") or str(answer.question_id),
            options.get(answer.value, answer.value),
            answer.value == key if key is not None and answer.value in options else None,
            image=image,
            correct_answer=options.get(key),
            explanation=item.get("explanation") if image else None,
            sources=sources,
        ))
    result = AssessmentResult(attempt.id, snapshot["title"], kind, attempt.submitted_at,
                              tuple(answers), snapshot.get("version_number"))
    work.assessment_results.add(result)
    return result
