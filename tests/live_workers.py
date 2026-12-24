import argparse
import json
import logging
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from uuid import UUID

import httpx

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("live-workers")


def wait_for(check, description, seconds=100):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if result := check():
            return result
        time.sleep(2)
    raise AssertionError(f"Timed out: {description}")


def baseline(directory):
    from app.storage.database import get_engine
    from app.storage.models import ArticleIndex
    from sqlalchemy import select
    with get_engine().connect() as connection:
        ids = list(connection.scalars(select(ArticleIndex.id)))
    (directory / "article-baseline.json").write_text(json.dumps(ids), encoding="utf-8")


def crawl(directory):
    from app.services.articles import get_article_service
    from app.tasks import crawl_commons_gallery
    from app.worker import settings

    crawl_commons_gallery()
    index = get_article_service().index
    older = set(json.loads((directory / "article-baseline.json").read_text(encoding="utf-8")))

    def category_candidates():
        with closing(sqlite3.connect(settings.article_db)) as connection:
            rows = connection.execute(
                "SELECT category, article_id FROM discovered_article_categories ORDER BY article_id DESC"
            ).fetchall()
        groups = {category: [article for name, article in rows if name == category]
                  for category in ("salary", "professions")}
        if not all(groups.values()):
            return None
        known = index.known_ids([item for group in groups.values() for item in group])
        candidates = {category: [item for item in group if item in known] for category, group in groups.items()}
        return candidates if all(candidates.values()) else None

    candidates = wait_for(category_candidates, "both journals discovered and saved", 360)
    deadline = time.monotonic() + 38
    while time.monotonic() < deadline:
        candidates = category_candidates()
        if all(any(item not in older for item in group) for group in candidates.values()):
            break
        time.sleep(2)

    base = os.environ["CONTENT_CRAWLER_URL"]
    used = set()
    for category, group in candidates.items():
        ordered = sorted(group, key=lambda article_id: article_id in older)
        article_id = next(item for item in ordered if item not in used)
        used.add(article_id)
        response = httpx.get(f"{base}/articles/{article_id}", timeout=12)
        response.raise_for_status()
        document = response.json()
        key = index.get_key(article_id)
        assert document == get_article_service().objects.get(key)
        values = {"article_id": article_id, "object_key": key, "url": document["url"],
                  "fresh": article_id not in older, "category": category}
        (directory / f"{category}.json").write_text(json.dumps(values), encoding="utf-8")
        log.info("Habr journal verified: %s (%d indexed links)", values, len(group))

    keys = httpx.get(f"{base}/commons-images/keys", timeout=12)
    keys.raise_for_status()
    store = get_article_service().objects
    records = []
    for row in keys.json():
        document = store.get(row["object_key"])
        image = httpx.get(f"{base}/commons-images/{row['id']}/photo", timeout=12)
        image.raise_for_status()
        head = store.client.head_object(Bucket=store.bucket, Key=f"wikimedia/images/{row['id']}/photo")
        assert image.content and len(image.content) == head["ContentLength"] and document["caption"]
        records.append({"id": row["id"], "key": row["object_key"], "name": document["name"]})
    assert records
    (directory / "commons.json").write_text(json.dumps(records), encoding="utf-8")
    log.info("Wikimedia photo and S3 metadata verified for %d files", len(records))


def content(directory):
    from app.database import engine
    from app.jobs.import_snapshot import import_snapshot
    from app.models import ArticleChunk, Draft, RawSnapshot, SnapshotProcessing
    from app.tasks import scan_commons_images
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    scan_commons_images()
    for category in ("salary", "professions"):
        path = directory / f"{category}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        import_snapshot(data["article_id"], data["object_key"], generate_drafts=True)

    def check_article(data):
        with Session(engine()) as session:
            raw = session.scalar(select(RawSnapshot).where(
                RawSnapshot.bucket == os.getenv("CONTENT_S3_BUCKET", "factoryquiz"),
                RawSnapshot.object_key == data["object_key"],
            ))
            state = session.get(SnapshotProcessing, raw.id) if raw else None
            if state is None or not state.normalized_at or not state.drafts_finished_at:
                return None
            drafts = {draft.kind:str(draft.id) for draft in session.scalars(
                select(Draft).where(Draft.source_version_id == state.source_version_id))}
            if drafts.keys() != {"quiz", "poll"}:
                raise AssertionError(f"{data['article_id']}: {state.quiz_generation_error}")
            chunks = list(session.scalars(select(ArticleChunk)
                          .where(ArticleChunk.source_version_id == state.source_version_id)))
            assert chunks and all(len(chunk.embedding) == 384 for chunk in chunks)
            for chunk in chunks:
                if sections := raw.payload.get("sections"):
                    section = sections[chunk.section_index]
                    assert chunk.section_heading == section["heading"]
                    assert " ".join(chunk.text.split()) in " ".join(section["text"].split())
            quiz = session.get(Draft, UUID(drafts["quiz"]))
            by_id = {str(c.id): c for c in chunks}
            questions = []
            for question in quiz.payload["questions"]:
                options = question["options"]
                correct, = [item["text"] for item in options if item["id"] == question["correct_option_id"]]
                assert len({item["text"].casefold() for item in options}) == 4
                evidence = question["evidence"][0]
                assert evidence["quote"] in by_id[evidence["chunk_id"]].text
                assert correct in evidence["quote"]
                questions.append({"text": question["text"], "correct": correct, "quote": evidence["quote"]})
            response = httpx.post(os.environ["CONTENT_PROCESSOR_URL"] + "/chunks/search", json={
                "source_version_id": str(state.source_version_id), "embedding_model": chunks[0].embedding_model,
                "embedding": list(chunks[0].embedding), "limit": 1,
            }, timeout=12)
            response.raise_for_status()
            assert response.json()[0]["id"] in {str(chunk.id) for chunk in chunks}
            return dict(data, version_id=str(state.source_version_id), drafts=drafts, chunks=len(chunks),
                        sections=len(raw.payload.get("sections") or []), questions=questions)

    for category in ("salary", "professions"):
        path = directory / f"{category}.json"
        values = json.loads(path.read_text(encoding="utf-8"))
        result = wait_for(lambda: check_article(values), f"{category} normalization and draft generation", 140)
        path.write_text(json.dumps(result), encoding="utf-8")
        log.info("Worker processed Habr journal %s: %s", category, result)

    path = directory / "commons.json"
    records = json.loads(path.read_text(encoding="utf-8"))
    def photo_drafts():
        with Session(engine()) as session:
            drafts = {str(draft.source_version_id): draft for draft in session.scalars(select(Draft)
                      .where(Draft.source_version_id.in_([UUID(row["id"]) for row in records])))}
            if len(drafts) != len(records):
                return None
            return [dict(row, draft=str(drafts[row["id"]].id)) for row in records
                    if drafts[row["id"]].status != "rejected"]
    records = wait_for(photo_drafts, "Wikimedia image draft processing")
    path.write_text(json.dumps(records), encoding="utf-8")
    log.info("Worker processed %d Wikimedia image drafts", len(records))


def auto_publish(directory):
    from sqlalchemy import func, select

    from app.infrastructure.db_context import DbContext
    from app.infrastructure.models import DraftPublicationModel
    from app.jobs.popular_drafts import huey, publish_popular_polls

    log_path = directory / "Backend.worker.err.log"
    db = DbContext.from_env()
    def count_polls():
        with db.transaction() as session:
            return session.scalar(select(func.count()).select_from(DraftPublicationModel)
                                  .where(DraftPublicationModel.kind == "poll"))

    try:
        before = count_polls()
        for _ in range(2):
            task = publish_popular_polls.s()
            huey.enqueue(task)
            wait_for(lambda: any(task.id in line and "executed in" in line for line in
                     log_path.read_text(encoding="utf-8", errors="replace").splitlines()),
                     f"Backend consumer ranked poll task {task.id}")
            after = count_polls()
            assert 0 <= after - before <= 5
            log.info("Backend consumer executed ranked poll task %s, created=%d", task.id, after - before)
            before = after
    finally:
        db.close()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("stage", choices=("baseline", "crawl", "content", "auto_publish"))
    cli.add_argument("directory", type=Path)
    args = cli.parse_args()
    globals()[args.stage](args.directory)
