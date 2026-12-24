"""Run individual pipeline checks under each service's Python environment."""
import argparse
import json
import logging
import os
from pathlib import Path
from unittest.mock import patch

import httpx

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("pipeline")


def crawl(result: Path) -> None:
    from app.models import ArticleLink
    from app.services.articles import get_article_service
    from app.tasks import huey, parse_article_page

    service = get_article_service()
    selected = None
    replay_id = os.getenv("PIPELINE_REPLAY_ARTICLE_ID")
    try:
        if replay_id:
            article = service.get(int(replay_id))
            selected = ArticleLink(article.id, article.url)
        else:
            for page in (1, 2, 4, 5, 6, 3):
                if selected:
                    break
                for category in ("salary", "professions"):
                    selected = crawl_journal_page(category, page, service, huey, parse_article_page)
                    if selected:
                        break
        if selected is None:
            raise AssertionError("Could not crawl a new real article")
        key = service.index.get_key(selected.id)
        assert key and service.objects.get(key)["id"] == selected.id
        assert service.objects.client.head_object(Bucket=service.objects.bucket, Key=key)["ContentType"] == "application/json"
        article_response = httpx.get(f"{os.environ['CONTENT_CRAWLER_URL']}/articles/{selected.id}", timeout=10)
        article_response.raise_for_status()
        assert article_response.json() == service.objects.get(key)
        with patch("app.jobs.article_page.download", side_effect=AssertionError("Duplicate downloaded")) as download_again:
            parse_article_page(selected.id, selected.url)
            huey.execute(huey.dequeue())
            download_again.assert_not_called()
        result.write_text(json.dumps({"article_id": selected.id, "object_key": key, "url": selected.url}), encoding="utf-8")
        log.info("crawler_and_s3_verified article_id=%s object_key=%s", selected.id, key)
    finally:
        huey.storage.close()


def crawl_journal_page(category, page, service, huey, parse_article_page):
    from app.http import download
    from app.parsing.journal import JOURNALS, parse_journal

    url = JOURNALS[category] + (f"?page={page}" if page != 1 else "")
    try:
        links, _ = parse_journal(download(url), url)
    except httpx.HTTPError as error:
        log.warning("Journal unavailable category=%s page=%s error=%s", category, page, type(error).__name__)
        return None
    existing = service.known_ids([link.id for link in links])
    for link in [link for link in links if link.id not in existing][:5]:
        parse_article_page(link.id, link.url)
        while task := huey.dequeue():
            huey.execute(task)
        if service.contains(link.id):
            return link
    return None


def normalize(result: Path) -> None:
    from sqlalchemy import func, select
    from sqlalchemy.orm import Session

    from app.database import engine
    from app.ingestion.service import importer
    from app.jobs.import_snapshot import import_snapshot
    from app.models import ArticleChunk, Draft, RawSnapshot, SnapshotProcessing
    from app.normalization.embeddings import MODEL_NAME, embedder
    from app.tasks import huey

    values = json.loads(result.read_text(encoding="utf-8"))
    article_id = values["article_id"]
    matched = next(k for k in importer().crawler.get_keys(article_id - 1).items if k.id == article_id)
    assert matched.object_key == values["object_key"]

    def drain() -> None:
        while task := huey.dequeue():
            huey.execute(task)
        assert not huey.scheduled(), "A processing task was deferred"

    try:
        import_snapshot(article_id, matched.object_key, generate_drafts=True)
        drain()
        with patch.object(importer().storage, "read", side_effect=AssertionError("Duplicate S3 import")) as read:
            import_snapshot(article_id, matched.object_key, generate_drafts=True)
            drain()
            read.assert_not_called()
        with Session(engine()) as session:
            raw = session.execute(select(RawSnapshot).where(RawSnapshot.article_id == article_id)).scalar_one()
            state = session.get(SnapshotProcessing, raw.id)
            assert state.normalized_at and state.drafts_finished_at, state.quiz_generation_error
            query = select(ArticleChunk).where(ArticleChunk.source_version_id == state.source_version_id)
            chunks = list(session.scalars(query.order_by(ArticleChunk.position)))
            assert len(chunks) > 1 and all(len(chunk.embedding) == 384 for chunk in chunks)
            drafts = {item.kind:str(item.id) for item in session.scalars(
                select(Draft).where(Draft.source_version_id == state.source_version_id)
            )}
            assert drafts.keys() == {"quiz", "poll"}, state.quiz_generation_error
            values.update(version_id=str(state.source_version_id), drafts=drafts, chunks=len(chunks))
            response = httpx.post(os.environ["CONTENT_PROCESSOR_URL"] + "/chunks/search", json={
                "source_version_id": values["version_id"],
                "embedding_model": MODEL_NAME,
                "embedding": list(chunks[0].embedding),
                "limit": 1,
            }, timeout=10)
            response.raise_for_status()
            assert response.json()[0]["id"] == str(chunks[0].id)
        result.write_text(json.dumps(values), encoding="utf-8")
        log.info("normalization_and_drafts_verified article_id=%s chunks=%s drafts=%s", article_id, values["chunks"], drafts)
    finally:
        huey.storage.close()


def backend(result: Path) -> None:
    from uuid import UUID

    from sqlalchemy import func, select

    from app.infrastructure.db_context import DbContext
    from app.infrastructure.models import AssessmentAttemptModel, AssessmentResultModel, DraftPublicationModel

    values = json.loads(result.read_text(encoding="utf-8"))
    base = os.environ.get("PIPELINE_BACKEND_URL", "http://127.0.0.1:8000")
    with httpx.Client(base_url=base, timeout=15) as client:
        for role in ("ADMIN", "USER"):
            request = {
                "username": os.environ[f"PIPELINE_{role}_USER"],
                "password": os.environ[f"PIPELINE_{role}_PASSWORD"],
            }
            response = client.post("/auth/login", json=request)
            response.raise_for_status()
            values[role + "_headers"] = {"Authorization": "Bearer " + response.json()["access_token"]}
        admin, user = values.pop("ADMIN_headers"), values.pop("USER_headers")
        assert client.get("/admin/drafts", headers=user).status_code == 403
        published = {}
        titles = {}
        submissions = {}
        for kind, draft_id in values["drafts"].items():
            selected = client.get(f"/admin/drafts/{draft_id}", headers=admin)
            selected.raise_for_status()
            draft = selected.json()
            assert draft["source_url"] == values["url"]
            payload = draft["payload"]
            payload["title"] = f"Pipeline {kind} {values['article_id']}"
            payload["questions"][0]["text"] = "Edited preview question"
            if kind == "quiz":
                for question in payload["questions"]:
                    evidence = question["evidence"][0]
                    check = httpx.get(os.environ["CONTENT_PROCESSOR_URL"] + evidence["chunk_url"], timeout=8)
                    check.raise_for_status()
                    assert evidence["quote"] in check.json()["text"]
            path = f"/admin/drafts/{draft_id}/publish"
            created = client.post(path, headers=admin, json=payload)
            expected_statuses = (200, 201) if os.getenv("PIPELINE_REPLAY_ARTICLE_ID") else (201,)
            assert created.status_code in expected_statuses, created.text
            entity = created.json()
            titles[kind] = entity["payload"]["title"]
            retry = client.post(path, headers=admin, json=payload)
            assert retry.status_code == 200 and retry.json()["assessment_id"] == entity["assessment_id"]
            start = client.post("/attempts", headers=user, json={kind+"_id":entity["assessment_id"]})
            assert start.status_code == 201, start.text
            attempt = "/attempts/" + start.json()["id"]
            assert client.get(attempt+"/result", headers=user).status_code == 409
            assert client.get(attempt+"/result", headers=admin).status_code == 404
            read = client.get(attempt+"/options", headers=user)
            read.raise_for_status()
            answers = [{"question_id":question,"value":opts[0]["id"]} for question, opts in read.json().items()]
            assert answers and all("correct_option_id" not in o for options in read.json().values() for o in options)
            invalid = [dict(answers[0],value="unknown"),*answers[1:]]
            assert client.post(attempt+"/submit",headers=user,json={"answers":invalid}).status_code==422
            submitted = client.post(attempt+"/submit", headers=user, json={"answers":answers})
            assert submitted.status_code==200,submitted.text
            result_response = client.get(attempt+"/result", headers=user)
            result_response.raise_for_status()
            report = result_response.json()
            assert report["kind"] == kind and len(report["answers"]) == len(answers)
            if kind == "quiz":
                assert report["graded_count"] == len(answers)
                assert report["correct_count"] == sum(
                    question["options"][0]["id"] == question["correct_option_id"]
                    for question in entity["payload"]["questions"]
                )
            else:
                assert report["graded_count"] == 0
                assert all(answer["correct"] is None for answer in report["answers"])
            assert client.post(attempt+"/submit",headers=user,json={"answers":answers}).status_code==409
            submissions[UUID(start.json()["id"])] = answers
            published[kind] = entity["assessment_id"]
        history = client.get("/attempts/results", headers=user)
        history.raise_for_status()
        assert {str(attempt_id) for attempt_id in submissions} <= {item["attempt_id"] for item in history.json()}
        db = DbContext.from_env()
        try:
            with db.transaction() as session:
                assert session.scalar(select(func.count()).select_from(DraftPublicationModel)
                    .where(DraftPublicationModel.version_id==UUID(values["version_id"])))==2
                for attempt_id, answers in submissions.items():
                    attempt = session.get(AssessmentAttemptModel, attempt_id)
                    assert attempt.submitted_at and attempt.answer_set
                    assert len(attempt.answer_set.entries) == len(answers)
                    result_row = session.get(AssessmentResultModel, attempt_id)
                    assert result_row and len(result_row.answers) == len(answers)
        finally:
            db.close()
        values["published"] = published
        values["titles"] = titles
        result.write_text(json.dumps(values), encoding="utf-8")
        log.info("publication_and_attempts_verified article_id=%s assessments=%s", values["article_id"], published)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("stage", choices=("crawl", "normalize", "backend"))
    cli.add_argument("result", type=Path)
    args = cli.parse_args()
    globals()[args.stage](args.result)
