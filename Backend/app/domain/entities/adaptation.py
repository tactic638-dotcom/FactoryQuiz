from dataclasses import dataclass, replace
from typing import Literal

Difficulty = Literal["easy", "medium", "hard"]
LEVELS = ("easy", "medium", "hard")
WINDOW = 10
RULE_VERSION = 1


@dataclass(frozen=True, slots=True)
class AdaptationProfile:
    level: int = 1
    generation: int = 0
    answers: tuple[bool, ...] = ()

    def observe(self, scores: tuple[bool, ...], generation: int) -> "AdaptationProfile":
        if generation != self.generation:
            return self
        pending = self.answers + scores
        while len(pending) >= WINDOW:
            window, pending = pending[:WINDOW], pending[WINDOW:]
            correct = sum(window)
            level = min(2, self.level + 1) if correct >= 8 else max(0, self.level - 1) if correct <= 4 else self.level
            if level != self.level:
                return AdaptationProfile(level=level, generation=self.generation + 1)
        return replace(self, answers=pending)

    def reset(self) -> "AdaptationProfile":
        return AdaptationProfile(generation=self.generation + 1)


def select_questions(questions: list[dict], level: int, limit: int) -> list[dict]:
    ranked = sorted(questions, key=lambda question: abs(
        LEVELS.index(question.get("difficulty") or "medium") - level
    ))
    chosen = {question["question_id"] for question in ranked[:limit]}
    return [question for question in questions if question["question_id"] in chosen]
