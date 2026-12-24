import hashlib
import json
import logging
import os
import sys
from pathlib import Path

import httpx

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("photo-test")


def crawler(result):
    from app.services.articles import get_article_service
    from app.tasks import crawl_commons_gallery, huey

    try:
        crawl_commons_gallery()
        while task := huey.dequeue():
            huey.execute(task)
        url = os.environ["CONTENT_CRAWLER_URL"]
        response = httpx.get(url + "/commons-images/keys", timeout=10)
        response.raise_for_status()
        keys = response.json()
        assert keys, "No Wikimedia snapshots indexed"
        store = get_article_service().objects
        values = []
        for record in keys:
            image_id = record["id"]
            metadata = store.get(record["object_key"])
            versioned = {key: value for key, value in metadata.items() if key not in {"id", "version"}}
            if hashlib.sha256(json.dumps(versioned, sort_keys=True).encode()).hexdigest() != metadata["version"]:
                continue
            photo = httpx.get(f"{url}/commons-images/{image_id}/photo", timeout=10)
            photo.raise_for_status()
            assert metadata["id"] == image_id and metadata["author"] and metadata["caption"]
            assert len(metadata["alternatives"]) == 3 and metadata["name"] not in metadata["alternatives"]
            obj = store.client.head_object(Bucket=store.bucket, Key=f"wikimedia/images/{image_id}/photo")
            assert photo.headers["content-type"] == obj["ContentType"] and len(photo.content) == obj["ContentLength"]
            values.append({"id": image_id, "key": record["object_key"], "name": metadata["name"]})
        assert values, "No Wikimedia snapshots with the current source format"
        result.write_text(json.dumps(values), encoding="utf-8")
        log.info("MinIO images and captions verified: %s", values)
    finally:
        huey.storage.close()


def content(result):
    from uuid import UUID

    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.database import engine
    from app.models import Draft
    from app.tasks import huey, scan_commons_images

    records = json.loads(result.read_text(encoding="utf-8"))
    try:
        for _ in range(2):
            scan_commons_images()
            while task := huey.dequeue():
                huey.execute(task)
        assert not huey.scheduled(), "Wikimedia import was deferred"
        with Session(engine()) as session:
            for record in records:
                query = select(Draft).where(Draft.source_version_id == UUID(record["id"]))
                draft = session.scalars(query).one()
                question = draft.payload["questions"][0]
                assert question["image"]["id"] == record["id"]
                assert sum(option["text"] == record["name"] and option["id"] == question["correct_option_id"]
                           for option in question["options"]) == 1
                record["draft"] = str(draft.id)
        result.write_text(json.dumps(records), encoding="utf-8")
        log.info("Idempotent draft creation verified for %s photographs", len(records))
    finally:
        huey.storage.close()


def backend(result):
    from uuid import UUID

    from app.infrastructure.db_context import DbContext
    from app.infrastructure.models import AssessmentResultModel

    records = json.loads(result.read_text(encoding="utf-8"))
    item = records[0]
    with httpx.Client(base_url=os.environ["PIPELINE_BACKEND_URL"], timeout=15) as client:
        def login(role):
            response = client.post("/auth/login", json={"username": os.environ[f"PIPELINE_{role}_USER"],
                                                       "password": os.environ[f"PIPELINE_{role}_PASSWORD"]})
            response.raise_for_status()
            return {"Authorization": f"Bearer {response.json()['access_token']}"}

        admin, user = login("ADMIN"), login("USER")
        photo = client.get(f"/media/{item['id']}")
        photo.raise_for_status()
        assert photo.content and photo.headers["content-type"].startswith("image/")
        response = client.get(f"/admin/drafts/{item['draft']}", headers=admin)
        response.raise_for_status()
        payload = response.json()["payload"]
        question = payload["questions"][0]
        correct = question["correct_option_id"]
        path = f"/admin/drafts/{item['draft']}/publish"
        publication = client.post(path, headers=admin, json=payload)
        assert publication.status_code in {200, 201}, publication.text
        repeat = client.post(path, headers=admin, json=payload)
        assert repeat.status_code == 200 and repeat.json() == publication.json()
        item["quiz_id"] = publication.json()["assessment_id"]
        item["title"] = payload["title"]
        response = client.post("/attempts", headers=user, json={"quiz_id": item["quiz_id"]})
        response.raise_for_status()
        attempt_id = response.json()["id"]
        attempt = f"/attempts/{attempt_id}"
        options = client.get(attempt+"/options", headers=user)
        options.raise_for_status()
        question_id = next(iter(options.json()))
        available = client.get(attempt+"/images", headers=user)
        available.raise_for_status()
        assert available.json()[question_id]["id"] == item["id"]
        assert "source_url" not in available.json()[question_id]
        assert "correct_option_id" not in options.text
        answer = {"question_id": question_id, "value": correct}
        sent = client.post(attempt+"/submit", headers=user, json={"answers":[answer]})
        sent.raise_for_status()
        saved = client.get(attempt+"/result", headers=user)
        saved.raise_for_status()
        report = saved.json()
        assert report["correct_count"] == 1 and report["graded_count"] == 1
        assert report["answers"][0]["correct_answer"] == item["name"]
        assert report["answers"][0]["image"]["source_url"].startswith("https://commons.wikimedia.org/")
        assert client.get(attempt+"/result", headers=admin).status_code == 404
        item["correct_label"] = item["name"]
        result.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
    db = DbContext.from_env()
    try:
        with db.transaction() as session:
            row = session.get(AssessmentResultModel, UUID(attempt_id))
            assert row.answers[0]["image"]["id"] == item["id"]
    finally:
        db.close()
    log.info("Published image quiz %s and persisted result %s", item["quiz_id"], attempt_id)


if __name__ == "__main__":
    globals()[sys.argv[1]](Path(sys.argv[2]))
