"""Exercise adaptation against a running Backend and its PostgreSQL database."""
import json
import os
from pathlib import Path
from uuid import uuid4

import httpx


def main():
    topic = f"Проверка адаптации {uuid4().hex[:8]}"
    base = os.environ.get("PIPELINE_BACKEND_URL", "http://127.0.0.1:8000")
    with httpx.Client(base_url=base, timeout=15) as client:
        def login(role):
            response = client.post("/auth/login", json={
                "username": os.environ[f"PIPELINE_{role}_USER"],
                "password": os.environ[f"PIPELINE_{role}_PASSWORD"],
            })
            response.raise_for_status()
            return {"Authorization": f"Bearer {response.json()['access_token']}"}

        admin, user = login("ADMIN"), login("USER")
        levels = ["easy", "easy", "medium", "medium", "hard", "hard"]

        def create(name):
            response = client.post("/admin/assessments", headers=admin, json={
                "kind": "quiz", "title": f"{topic}: {name}",
                "questions": [f"{name}: вопрос {i}" for i in range(len(levels))],
            })
            response.raise_for_status()
            quiz_id = response.json()["id"]
            path = f"/admin/assessments/quiz/{quiz_id}"
            content = client.get(path, headers=admin)
            content.raise_for_status()
            payload = content.json()
            payload["adaptation"] = {"topic": topic, "question_limit": 2}
            for question, difficulty in zip(payload["questions"], levels, strict=True):
                question.update(difficulty=difficulty, options=[
                    {"id": "yes", "text": "Верный вариант"}, {"id": "no", "text": "Неверный вариант"},
                ], correct_option_id="yes")
            response = client.post(path, headers=admin, json=payload)
            response.raise_for_status()
            return quiz_id, {q["question_id"]: q["difficulty"] for q in response.json()["questions"]}

        first, first_levels = create("первый квиз")
        second, second_levels = create("второй квиз")

        def start(quiz_id, expected, difficulty_map):
            response = client.post("/attempts", headers=user, json={"quiz_id": quiz_id})
            response.raise_for_status()
            path = "/attempts/" + response.json()["id"]
            form = client.get(path + "/form", headers=user)
            form.raise_for_status()
            form = form.json()
            assert form["difficulty"] == expected, form
            assert len(form["questions"]) == 2
            assert all(difficulty_map[q["id"]] == expected for q in form["questions"])
            assert "correct_option_id" not in json.dumps(form)
            return path, form

        def submit(attempt, value):
            path, form = attempt
            response = client.post(path + "/submit", headers=user, json={
                "answers": [{"question_id": q["id"], "value": value} for q in form["questions"]],
            })
            response.raise_for_status()
            result = client.get(path + "/result", headers=user)
            result.raise_for_status()
            assert result.json()["correct_count"] == (2 if value == "yes" else 0)
            return result.json()

        first_attempt = start(first, "medium", first_levels)
        previous_result = submit(first_attempt, "yes")
        for _ in range(4):
            submit(start(first, "medium", first_levels), "yes")
        hard = start(second, "hard", second_levels)

        reset = client.post("/adaptation/reset", headers=user, json={"topic": topic})
        reset.raise_for_status()
        assert reset.json()["level"] == "medium"
        assert client.get(hard[0] + "/form", headers=user).json() == hard[1]
        submit(hard, "yes")

        profiles = client.get("/adaptation", headers=user)
        profiles.raise_for_status()
        matching = next(row for row in profiles.json() if row["topic"] == topic.casefold())
        assert matching["answers"] == 0
        for _ in range(5):
            submit(start(second, "medium", second_levels), "no")
        start(first, "easy", first_levels)
        assert client.get(first_attempt[0] + "/result", headers=user).json() == previous_result
        print("PostgreSQL/API: medium to hard across quizzes; reset isolates started attempt; medium to easy; old result unchanged.")
        if path := os.getenv("ADAPTATION_TEST_MANIFEST"):
            Path(path).write_text(json.dumps({"topic": topic, "quiz": first}, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
