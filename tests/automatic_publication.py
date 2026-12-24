import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

from app.infrastructure.content_processor import ContentProcessorClient
from app.infrastructure.db_context import DbContext
from app.infrastructure.models import DraftPublicationModel


class AutomaticPublicationTest(unittest.TestCase):
    def test_real_ranked_polls_publish_once(self):
        base_url = os.environ["CONTENT_PROCESSOR_URL"]
        ranked = ContentProcessorClient(base_url).list(popular_polls=True)
        self.assertTrue(ranked, "The live ranking needs at least one normalized poll draft")
        expected = list(dict.fromkeys(draft.source_version_id for draft in ranked if draft.kind == "poll"))

        url = make_url(os.environ["DATABASE_URL"])
        schema = "factoryquiz_auto_" + uuid4().hex
        owner = DbContext(url.render_as_string())
        isolated_url = url.update_query_dict({"options": f"-csearch_path={schema}"}).render_as_string()
        try:
            with owner.engine.begin() as conn:
                conn.execute(CreateSchema(schema))
            with TemporaryDirectory() as work, patch.dict(os.environ, {
                "DATABASE_URL": isolated_url,
                "BACKEND_DRAFT_QUEUE_PATH": str(Path(work) / "auto.sqlite3"),
            }):
                from app.jobs.popular_drafts import huey, publish_popular_polls

                db = DbContext.from_env()
                try:
                    db.create_schema()
                    observed = set()
                    for _ in range(2):
                        publish_popular_polls()
                        while task := huey.dequeue():
                            huey.execute(task)
                        self.assertFalse(huey.scheduled())
                        with db.transaction() as session:
                            rows = session.execute(select(
                                DraftPublicationModel.version_id, DraftPublicationModel.kind,
                            )).all()
                            self.assertTrue(all(kind == "poll" for _, kind in rows))
                            current = {version for version, _ in rows}
                            self.assertTrue(observed.issubset(current))
                            self.assertLessEqual(len(current - observed), 5)
                            self.assertEqual(len(current), len(rows))
                            observed = current
                    self.assertEqual(observed, set(expected[:10]))
                    print(f"Automatic publication passed for {len(observed)} ranked poll versions")
                finally:
                    huey.storage.close()
                    db.close()
        finally:
            with owner.engine.begin() as conn:
                conn.execute(DropSchema(schema, cascade=True, if_exists=True))
            owner.close()


if __name__ == "__main__":
    unittest.main()
