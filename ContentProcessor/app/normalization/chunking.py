import re
from collections.abc import Iterator
from math import sqrt
from itertools import batched, chain

from app.normalization.embeddings import Embedder

TOKEN_LIMIT = 110
MIN_TOPIC_TOKENS = 40
TOPIC_SIMILARITY = 0.42
SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\n+")


def split_long_text(text: str, model: Embedder) -> Iterator[str]:
    if model.token_count(text) <= TOKEN_LIMIT:
        yield text
        return
    if len(text) < 2:
        raise ValueError("Input cannot be split within the token limit")
    middle = len(text) // 2
    split = text.rfind(" ", 0, middle + 1)
    if split <= 0:
        split = middle
    yield from split_long_text(text[:split].strip(), model)
    yield from split_long_text(text[split:].strip(), model)


def cosine(left: list[float], right: list[float]) -> float:
    magnitude = sqrt(sum(x * x for x in left) * sum(y * y for y in right))
    return sum(x * y for x, y in zip(left, right, strict=True)) / magnitude if magnitude else 0.0


def semantic_chunks(text: str, model: Embedder) -> list[str]:
    units = [
        unit
        for sentence in SENTENCE_BREAK.split(text.strip())
        if sentence.strip()
        for unit in split_long_text(sentence.strip(), model)
    ]
    if not units:
        return []
    vectors = chain.from_iterable(model.embed(list(batch)) for batch in batched(units, 64))
    previous = next(vectors)
    chunks: list[str] = []
    current = units[0]
    for unit, vector in zip(units[1:], vectors, strict=True):
        combined = f"{current}\n{unit}"
        exceeds_limit = model.token_count(combined) > TOKEN_LIMIT
        changes_topic = (
            model.token_count(current) >= MIN_TOPIC_TOKENS
            and cosine(previous, vector) < TOPIC_SIMILARITY
        )
        if exceeds_limit or changes_topic:
            chunks.append(current)
            current = unit
        else:
            current = combined
        previous = vector
    chunks.append(current)
    return chunks
