import argparse
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from uuid import uuid4

import httpx


class CrawlerTests(unittest.TestCase):
    def test_commons_gallery_requires_a_linked_unambiguous_species(self):
        from app.parsing.commons import GalleryPhoto, gallery_photos

        def tile(file, label):
            return (f'<li class="gallerybox"><div class="thumb"><a href="/wiki/File:{file}"></a></div>'
                    f'<div class="gallerytext">{label}</div></li>')

        species = '<i><a href="/wiki/Category:Alitta_succinea">Alitta succinea</a></i>'
        ambiguous = species + ' with <i>Some other animal</i>'
        missing = '<i><a href="/w/index.php?redlink=1">Polychaete errantia</a></i>'
        html = (tile("Worm.jpg", species + " (Pile Worm)") + tile("Copy.jpg", species) +
                tile("Diagram.svg", species) + tile("Two.jpg", ambiguous) + tile("Missing.jpg", missing))
        self.assertEqual(gallery_photos(html), [GalleryPhoto("File:Worm.jpg", "Alitta succinea", "Alitta succinea (Pile Worm)")])
        themed = gallery_photos("<h2>Marine worms</h2>" + html)
        self.assertEqual(themed[0].topic, "Marine worms")

    def test_canonical_redirect_keeps_article_id_and_https_host(self):
        from app.http import canonical_article_url

        source = "https://habr.com/ru/companies/habr_career/articles/123/"
        self.assertEqual(
            canonical_article_url(source, "/ru/companies/habr/articles/123/"),
            "https://habr.com/ru/companies/habr/articles/123/",
        )
        for location in (
            "/ru/companies/habr/articles/124/",
            "https://example.test/ru/articles/123/",
            "http://habr.com/ru/articles/123/",
        ):
            with self.subTest(location=location):
                self.assertIsNone(canonical_article_url(source, location))

    def test_special_project_redirect_is_deferred_without_retry(self):
        from app.http import download
        from app.jobs.page_runner import PageRunner
        from app.storage.leases import CrawlLeases

        url = "https://habr.com/ru/companies/habr_career/articles/123/"
        redirect = httpx.Response(302, headers={"Location": "/ru/specials/123/"})
        with TemporaryDirectory() as folder:
            leases = CrawlLeases(Path(folder) / "leases.db")
            leases.initialize()
            runner = PageRunner(leases, 180, 300)
            retries = []
            saved = []
            with patch("app.http.time.sleep"), patch("app.http.httpx.stream") as stream:
                stream.return_value.__enter__.return_value = redirect
                for _ in range(2):
                    runner.run("article:123", url, lambda: download(url), saved.append, retries.append)
                stream.assert_called_once()
            self.assertEqual(retries, [])
            self.assertEqual(saved, [])

    def test_pagination_deduplication_and_metrics(self):
        from app.models import ArticleLink
        from app.parsing.article import parse_article
        from app.parsing.journal import parse_journal

        url = "https://habr.com/ru/companies/habr_career/articles/123/"
        page = "https://career.habr.com/journal/salary"
        html = (f'<div class="title"><a href="{url}?foo=1">Title</a><a href="{url}">Duplicate</a></div>'
                '<a href="/journal/salary?page=2">2</a>')
        links, next_page = parse_journal(html, page)
        self.assertEqual(links, [ArticleLink(123, url)])
        self.assertEqual(next_page, page + "?page=2")
        body = (
            '<article><h1 class="article-title">Title</h1><time datetime="2026-01-01T10:00:00Z"></time>'
            '<span class="reach-counter"><span class="tm-icon-counter__value" title="31 234">31K</span></span>'
            '<span class="tm-votes-meter__value" title="Total: &#8593;19">+30</span>'
            '<div id="post-content-body"><ul><li>Parent<ul><li>Child</li></ul></li></ul>'
            '<table><tr><td><p>Cell</p></td></tr></table></div></article>'
        )
        parsed = parse_article(body, links[0])
        self.assertEqual((parsed.views, parsed.positive_votes, parsed.text), (31234, 19, "Parent\n\nChild\n\nCell"))

    def test_retry_after_and_stale_lease(self):
        from app.jobs.page_runner import PageRunner
        from app.storage.leases import CrawlLeases

        with TemporaryDirectory() as folder:
            leases = CrawlLeases(Path(folder) / "leases.db")
            leases.initialize()
            with patch("app.storage.leases.time.time", return_value=1000):
                old = leases.claim("lease", 1)
            with patch("app.storage.leases.time.time", return_value=1002):
                new = leases.claim("lease", 180)
                leases.release("lease", old)
                self.assertIsNotNone(new)
                self.assertIsNone(leases.claim("lease", 10))

            retry = []
            runner = PageRunner(leases, 180, 300)
            def fail():
                request = httpx.Request("GET", "https://habr.com/")
                httpx.Response(429, request=request, headers={"Retry-After":"600"}).raise_for_status()
            for _ in range(2):
                runner.run("article:1", "https://habr.com/", fail, lambda _: None, retry.append)
            self.assertEqual(retry, [600])


class ContentTests(unittest.TestCase):
    def test_rag_distinguishes_advice_from_a_definition(self):
        from app.generation.retrieved_quiz import grounded_question

        source = SimpleNamespace(id=uuid4(), url="https://habr.com/")
        chunk = SimpleNamespace(id=uuid4(), section_heading="Портфолио")
        quote = "Храните всё — грамоты, дипломы, ссылки на проекты и фотографии с мероприятий."
        question = grounded_question(source, "Портфолио", chunk, quote)
        self.assertIn("советует сохранять", question["text"])
        self.assertEqual(len({option["text"] for option in question["options"]}), 4)
        correct = next(option["text"] for option in question["options"]
                       if option["id"] == question["correct_option_id"])
        self.assertIn(correct, quote)
        self.assertEqual(question["evidence"][0]["quote"], quote)

    def test_semantic_split_bounded_embedding_batches(self):
        from app.normalization.chunking import semantic_chunks

        lengths = []
        class FakeEmbedder:
            def token_count(self, text):
                return len(text.split())

            def embed(self, texts):
                lengths.append(len(texts))
                return [[1., 0.] if text.startswith("First") else [0., 1.] for text in texts]

        left = ("First " * 45).strip() + "."
        right = ("Second " * 20).strip() + "."
        self.assertEqual(semantic_chunks(left + " " + right, FakeEmbedder()), [left, right])
        semantic_chunks(" ".join([left, right] * 40), FakeEmbedder())
        self.assertLessEqual(max(lengths), 64)

    def test_grounded_correct_answer_and_poll_options(self):
        from app.generation.drafts import generate_payload

        source = SimpleNamespace(id=uuid4(), url="https://habr.com/", title="Career")
        sentence = "The research observed a median compensation of 157 000 rubles per month."
        chunk = SimpleNamespace(id=uuid4(), text=sentence)
        quiz = generate_payload(source, [chunk], "quiz", 1)["questions"][0]
        correct = next(option["text"] for option in quiz["options"] if option["id"] == quiz["correct_option_id"])
        self.assertEqual(correct, "157 000")
        self.assertEqual(quiz["evidence"][0]["quote"], sentence)
        self.assertEqual(quiz["evidence"][0]["chunk_id"], str(chunk.id))
        poll = generate_payload(source, [chunk], "poll", 1)["questions"][0]
        self.assertNotIn("correct_option_id", poll)
        self.assertEqual(len(poll["options"]), 4)


class BackendTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv("DATABASE_URL"), "requires PostgreSQL")
    def test_quiz_command_and_query_share_transaction_and_roll_back(self):
        from app.application.Cqrs.Quiz.Command.CreateQuizCommand import CreateQuizCommand
        from app.application.Cqrs.Quiz.Query.GetQuiz import GetQuiz
        from app.infrastructure.db_context import DbContext

        db = DbContext.from_env()
        work = db.unit_of_work()
        try:
            with self.assertRaisesRegex(RuntimeError, "forced rollback"):
                with work.transaction():
                    quiz = CreateQuizCommand(work).execute_in_transaction("Pipeline rollback")
                    self.assertEqual(GetQuiz(work).execute_in_transaction(quiz.id), quiz)
                    raise RuntimeError("forced rollback")
            with work.transaction():
                self.assertIsNone(work.quizzes.get(quiz.id))
        finally:
            db.close()

    def test_invalid_correct_option_is_rejected(self):
        from pydantic import ValidationError
        from app.application.services.draft_schemas import DraftQuestion

        with self.assertRaises(ValidationError):
            DraftQuestion.model_validate({"text":"Question", "options":[
                {"id":"a","text":"First"}, {"id":"b","text":"Second"},
            ], "correct_option_id":"c"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("service", choices=("crawler", "content", "backend"))
    service = parser.parse_args().service
    case = {"crawler":CrawlerTests, "content":ContentTests, "backend":BackendTests}[service]
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(case))
    raise SystemExit(not result.wasSuccessful())
