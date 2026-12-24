import re
from collections import Counter
from collections.abc import Callable
from decimal import Decimal
from random import Random
from uuid import UUID

from app.models import ArticleChunk, SourceVersion
from app.schemas import DraftKind

WORD = re.compile(r"[A-Za-zА-Яа-яЁё][A-Za-zА-Яа-яЁё-]{5,}")
NUMBER = re.compile(r"(?<![\w.,])[0-9]+(?:[ \u00a0\u202f][0-9]{3})*(?:[.,][0-9]+)?(?!\w|[.,][0-9])")
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")


class InsufficientEvidence(ValueError):
    pass


def options_for(answer: str, distractors: list[str], seed: str) -> tuple[list[dict[str, str]], str]:
    choices = [answer, *distractors[:3]]
    Random(seed).shuffle(choices)
    options = [{"id": str(index), "text": text} for index, text in enumerate(choices, start=1)]
    return options, next(option["id"] for option in options if option["text"] == answer)


def numeric_distractors(answer: str) -> list[str]:
    value = Decimal(re.sub(r"[ \u00a0\u202f]", "", answer).replace(",", "."))
    if value == 0:
        alternatives = [Decimal(1), Decimal(2), Decimal(3)]
    elif value == value.to_integral_value():
        step = Decimal(1) if value < 30 or 1900 <= value <= 2100 else max(Decimal(1), value // 10)
        alternatives = [value - step, value + step, value + step * 2]
    else:
        step = Decimal(1).scaleb(value.as_tuple().exponent)
        alternatives = [value - step, value + step, value + step * 2]
    separator = next((character for character in answer if character in " \u00a0\u202f"), None)
    formatted = [
        format(item, ",f").replace(",", separator) if separator else format(item, "f")
        for item in alternatives
    ]
    return [item.replace(".", ",") if "," in answer else item for item in formatted]


def word_distractors(answer: str, words: Counter[str], sentence: str) -> list[str]:
    candidates = [
        word for word, _ in words.most_common()
        if word not in sentence.casefold()
        and not word.startswith(answer.casefold()[:4])
        and abs(len(word) - len(answer)) <= 4
    ]
    candidates.sort(key=lambda word: (word[-2:] != answer.casefold()[-2:], -words[word]))
    if answer[0].isupper():
        return [word.capitalize() for word in candidates[:3]]
    return candidates[:3]


def quiz_questions(
    source: SourceVersion, chunks: list[ArticleChunk], count: int,
    *, exclude: Callable[[str], bool] | None = None, numeric_only: bool = False,
) -> list[dict]:
    words = Counter(match.group().casefold() for chunk in chunks for match in WORD.finditer(chunk.text))
    sentences = [
        (chunk, sentence.strip())
        for chunk in chunks
        for sentence in SENTENCE.split(chunk.text)
        if 55 <= len(sentence.strip()) <= 280
        and sentence.strip().endswith((".", "!"))
        and (exclude is None or not exclude(sentence.strip()))
    ]
    questions = []
    used_sentences: set[str] = set()
    used_answers: set[str] = set()
    for pattern in ((NUMBER,) if numeric_only else (NUMBER, WORD)):
        for chunk, sentence in sentences:
            if sentence in used_sentences:
                continue
            candidates = list(pattern.finditer(sentence))
            if pattern is NUMBER:
                # A year is often already present in the article title.
                candidates.sort(key=lambda match: match.group() in source.title)
            else:
                candidates.sort(key=lambda match: (-words[match.group().casefold()], match.start()))
            for match in candidates:
                answer = match.group()
                if match.start() < 5 or answer.casefold() in used_answers:
                    continue
                if len(re.findall(rf"(?<!\w){re.escape(answer)}(?!\w)", sentence, flags=re.IGNORECASE)) != 1:
                    continue
                distractors = numeric_distractors(answer) if pattern is NUMBER else word_distractors(answer, words, sentence)
                if len({word.casefold() for word in distractors} | {answer.casefold()}) != 4:
                    continue
                options, correct = options_for(answer, distractors, f"{chunk.id}:{match.start()}:{sentence}")
                masked = sentence[:match.start()] + "___" + sentence[match.end():]
                questions.append({
                    "text": f"Что пропущено в цитате из статьи? «{masked}»",
                    "options": options,
                    "correct_option_id": correct,
                    "explanation": "Правильный вариант восстанавливает цитату из источника.",
                    "evidence": [{
                        "chunk_id": str(chunk.id),
                        "chunk_url": f"/sources/{source.id}/chunks/{chunk.id}",
                        "source_url": source.url,
                        "quote": sentence,
                    }],
                })
                used_sentences.add(sentence)
                used_answers.add(answer.casefold())
                break
            if len(questions) == count:
                return questions
    raise InsufficientEvidence(f"Only {len(questions)} grounded questions could be generated")


def poll_questions(topic: str, count: int) -> list[dict]:
    prompts = [
        (f"Как вы оцениваете свой опыт по теме «{topic}»?",
         ["Нет опыта", "Начинаю разбираться", "Есть практический опыт", "Уверенно применяю знания"]),
        ("Что по этой теме вам полезнее всего узнать?",
         ["С чего начать", "Какие навыки развивать", "Как применить знания на практике", "Как оценить свой прогресс"]),
        ("Какой материал помог бы вам лучше разобраться в теме?",
         ["Пример из практики", "Пошаговое руководство", "Разбор типичных ошибок", "Интервью со специалистом"]),
        ("Что сильнее всего мешает вам углубиться в эту тему?",
         ["Не хватает времени", "Неясно, с чего начать", "Мало подходящих примеров", "Ничего не мешает"]),
        ("Планируете ли вы изучать эту тему дальше?",
         ["Да, в ближайшее время", "Позже", "Пока не решил", "Нет"]),
    ]
    return [
        {"text": prompt, "options": [{"id": str(i), "text": option} for i, option in enumerate(choices, start=1)]}
        for prompt, choices in prompts[:count]
    ]


def generate_payload(source: SourceVersion, chunks: list[ArticleChunk], kind: DraftKind, count: int) -> dict:
    if not chunks:
        raise InsufficientEvidence("Normalize the source before generating a draft")
    topic = source.title.strip()
    if len(topic) > 160:
        topic = topic[:157].rstrip() + "…"
    if kind == "quiz":
        return {"title": f"Квиз по статье «{topic}»", "questions": quiz_questions(source, chunks, count)}
    questions = poll_questions(topic, count)
    for question in questions:
        question["topic_source"] = {"title": source.title, "url": source.url}
    return {"title": f"Опрос по теме «{topic}»", "questions": questions}
