import re
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.generation.drafts import InsufficientEvidence, SENTENCE, numeric_distractors, options_for, quiz_questions
from app.models import ArticleChunk, SourceVersion
from app.normalization.embeddings import MODEL_DIMENSIONS, MODEL_NAME, embedder

DEFINITION = re.compile(r"^([\w][\w -]{2,55})\s+[—–]\s+(это\s+.+)[.!]$", re.IGNORECASE)
CAUSE = re.compile(r"^(.{12,150}?)\s*,?\s+(?:потому что|поскольку|так как)\s+(.+)[.!]$", re.IGNORECASE)
SALARY = re.compile(r"средняя зарплата (.+?) составляет ([0-9]+) тысяч рублей в месяц", re.IGNORECASE)
DUTIES = re.compile(r"([\w-]+) отвечает как за (.+), так и за (.+)[.!]$", re.IGNORECASE)
CLASSIFICATION = re.compile(r"^(.{10,130}?) делятся на (?:два|три|четыре) типа:\s*(.+)[.!]$")
PRESERVE = re.compile(r"^Храните всё\s*[—–:]\s*(.+)[.!]$", re.IGNORECASE)
BENEFITS = re.compile(r"^(.{10,110}?) решает сразу три задачи:\s*(.+)[.!]$", re.IGNORECASE)
ADMISSION = re.compile(r"^Многие вузы учитывают (.+?) как\s+индивидуальное достижение[.!]$", re.IGNORECASE)
RANKING = re.compile(r"^Алгоритм сравнивает (.+?) с\s+(.+?) и сортирует отклики по\s+релевантности[.!]$", re.IGNORECASE)
GUEST = re.compile(r"^Теперь (откликнуться .+?) можно (без\s+регистрации)[.!]$", re.IGNORECASE)
TARIFF = re.compile(r"^Запустили новый тариф для\s+(.+)[.!]$", re.IGNORECASE)
EDITORIAL = re.compile(
    r"^(?:сегодня в нашей рубрике|в (?:этой )?статье|расскажем|подписывайтесь|вот свежие вакансии|"
    r"сезон рекапов|для начала немного цифр|успейте|попросите коллег|расскажите в комментариях)", re.IGNORECASE,
)


def question_priority(quote: str) -> int:
    if any(pattern.search(quote) for pattern in (SALARY, DUTIES, DEFINITION, CLASSIFICATION,
                                               PRESERVE, BENEFITS, ADMISSION, RANKING, GUEST, TARIFF)):
        return 2
    return int(CAUSE.fullmatch(quote) is not None)


def retrieved_quiz(session: Session, source: SourceVersion, count: int) -> dict:
    section_rows = session.execute(
        select(ArticleChunk.section_index, ArticleChunk.section_heading)
        .where(ArticleChunk.source_version_id == source.id, ArticleChunk.embedding_model == MODEL_NAME)
        .distinct().order_by(ArticleChunk.section_index)
    ).all()
    if not section_rows:
        raise InsufficientEvidence("No searchable sections for this edition")
    topics = [heading or source.title for _, heading in section_rows]
    vectors = embedder().embed([f"{topic}. Определение, причина, назначение, результат, вывод." for topic in topics])
    candidates = defaultdict(list)
    for (index, _), topic, vector in zip(section_rows, topics, vectors, strict=True):
        query = select(ArticleChunk).where(
            ArticleChunk.source_version_id == source.id,
            ArticleChunk.section_index == index,
            ArticleChunk.embedding_model == MODEL_NAME,
            func.vector_dims(ArticleChunk.embedding) == MODEL_DIMENSIONS,
        ).order_by(ArticleChunk.embedding.l2_distance(vector), ArticleChunk.position).limit(4)
        for chunk in session.scalars(query):
            for quote in SENTENCE.split(chunk.text):
                quote = quote.strip()
                if 55 <= len(quote) <= 360 and quote.endswith((".", "!")) and not EDITORIAL.match(" ".join(quote.split())):
                    candidates[index].append((topic, chunk, quote))

    questions, seen, prompts, used_sections = [], set(), set(), set()
    pool = [item for section in candidates.values() for item in section]
    for distinct_sections in (True, False):
        for topic, chunk, quote in sorted(pool, key=lambda item: -question_priority(item[2])):
            if len(questions) == count:
                break
            if quote in seen or distinct_sections and chunk.section_index in used_sections:
                continue
            if not question_priority(quote):
                continue
            question = grounded_question(source, topic, chunk, quote)
            if question["text"].casefold() in prompts:
                continue
            seen.add(quote)
            prompts.add(question["text"].casefold())
            used_sections.add(chunk.section_index)
            questions.append(question)
    if len(questions) < count:
        # A literal fact check is safer than inventing generic claims about a section.
        eligible = {chunk.id: chunk for _, chunk, _ in pool}
        for needed in range(count - len(questions), 0, -1):
            try:
                extra = quiz_questions(source, list(eligible.values()), needed, numeric_only=True,
                                       exclude=lambda quote: bool(EDITORIAL.match(" ".join(quote.split()))))
            except InsufficientEvidence:
                continue
            for question in extra:
                evidence = question["evidence"][0]
                if evidence["quote"] in seen or EDITORIAL.match(" ".join(evidence["quote"].split())):
                    continue
                chunk = next(chunk for identity, chunk in eligible.items() if str(identity) == evidence["chunk_id"])
                evidence["section_heading"] = chunk.section_heading
                questions.append(question)
            break
    if not questions:
        raise InsufficientEvidence("No complete sentences in the retrieved sections")
    return {"title": f"Квиз по статье «{source.title[:160]}»", "questions": questions}


def grounded_question(source: SourceVersion, topic: str, chunk: ArticleChunk, quote: str) -> dict:
    if match := TARIFF.fullmatch(quote):
        answer = match[1]
        prompt = "Для какой задачи в статье описан новый тариф?"
        alternatives = ["Для индивидуальных консультаций соискателей", "Для публикации образовательных курсов",
                        "Для расчёта отпускных и ведения календаря"]
    elif match := RANKING.fullmatch(quote):
        answer = match[1]
        prompt = f"Что алгоритм сравнивает с {match[2]}, чтобы отсортировать отклики?"
        alternatives = ["Город проживания и дату регистрации", "Количество предыдущих откликов",
                        "Желаемую зарплату и возраст кандидатов"]
    elif match := GUEST.fullmatch(quote):
        answer = match[2]
        prompt = "Можно ли откликнуться на вакансию без аккаунта?"
        alternatives = ["Только после создания аккаунта", "Только через аккаунт работодателя",
                        "Только после регистрации и подтверждения подписки"]
    elif match := PRESERVE.fullmatch(quote):
        answer = match[1]
        prompt = "Какие материалы автор советует сохранять для портфолио?"
        alternatives = [
            "Только школьные табели и выписки с оценками",
            "Только рекомендации преподавателей и резюме",
            "Только список планируемых проектов и учебное расписание",
        ]
    elif match := BENEFITS.fullmatch(quote):
        subject, answer = match.groups()
        prompt = f"Какие три задачи решает {subject[:1].lower() + subject[1:110]}, по словам автора?"
        alternatives = [
            "Заменяет вступительные экзамены, гарантирует работу и даёт право на стипендию",
            "Помогает выбрать школу, получить диплом и подтвердить профессиональную квалификацию",
            "Сокращает срок обучения, заменяет собеседование и отменяет испытательный срок",
        ]
    elif match := ADMISSION.fullmatch(quote):
        answer = match[1]
        prompt = "Что многие вузы учитывают как индивидуальное достижение при поступлении?"
        alternatives = [
            "Наличие личного сайта без описания выполненных работ",
            "Участие в обычных школьных занятиях по расписанию",
            "Самостоятельно составленный список будущих проектов",
        ]
    elif match := SALARY.search(quote):
        role, number = match.groups()
        answer = f"{number} тысяч рублей в месяц"
        prompt = f"Какую среднюю зарплату {role} приводит автор?"
        alternatives = [f"{value} тысяч рублей в месяц" for value in numeric_distractors(number)]
    elif match := DUTIES.search(quote):
        role, first, second = match.groups()
        answer = f"как за {first}, так и за {second}"
        prompt = f"Какие две области работы {role} выделяет автор?"
        alternatives = [
            "За подбор сотрудников и распределение фонда оплаты труда",
            "За согласование договоров и управление закупками",
            "За обучение сотрудников и техническую поддержку",
        ]
    elif match := CLASSIFICATION.fullmatch(quote):
        subject, answer = match.groups()
        prompt = f"На какие типы автор делит «{subject.rstrip(',')}»?"
        alternatives = [
            "Платные и бесплатные", "Экспериментальные и серийные", "Мобильные и настольные",
        ]
    elif match := DEFINITION.fullmatch(quote):
        term, answer = match.groups()
        term = re.sub(r"^(?:По факту|На практике|Иными словами)\s+", "", term, flags=re.IGNORECASE)
        prompt = f"Как автор определяет понятие «{term}»?"
        alternatives = [
            "Условное обозначение, для которого автор не приводит определения",
            "Название раздела, которое не обозначает отдельное понятие",
            "Гипотетический пример, который автор предлагает исключить",
        ]
    elif match := CAUSE.fullmatch(quote):
        effect, answer = match.groups()
        prompt = f"Чем автор объясняет следующее: «{effect.rstrip(',')}»?"
        alternatives = [
            "Автор объясняет это исключительно случайностью",
            "Автор связывает это только с изменением требований",
            "Автор не приводит причины и оставляет вопрос открытым",
        ]
    else:
        answer = quote
        prompt = f"Какое из утверждений действительно содержится в разделе «{topic[:150]}»?"
        alternatives = [
            "Автор утверждает, что описанный результат всегда одинаков при любых условиях.",
            "Автор считает, что обсуждаемая тема не имеет практического применения.",
            "Автор предлагает отказаться от рассмотренного подхода во всех случаях.",
        ]
    choices = {answer.strip().casefold()}
    distractors = []
    for candidate in alternatives + [
        "Автор оставляет вопрос открытым.", "Автор ссылается только на личное предположение.",
        "Автор считает этот вопрос не относящимся к обсуждаемой теме.",
        "Автор предлагает проверить это в отдельном эксперименте.",
    ]:
        normalized = candidate.strip().casefold()
        if normalized not in choices:
            choices.add(normalized)
            distractors.append(candidate)
    options, correct = options_for(answer, distractors, f"{chunk.id}:{quote}")
    return {
        "text": prompt, "options": options, "correct_option_id": correct,
        "difficulty": "medium" if CAUSE.fullmatch(quote) or BENEFITS.fullmatch(quote) else "easy",
        "explanation": "Правильный вариант подтверждается приведённой цитатой.",
        "evidence": [{
            "chunk_id": str(chunk.id), "chunk_url": f"/sources/{source.id}/chunks/{chunk.id}",
            "source_url": source.url, "quote": quote,
            "section_heading": chunk.section_heading or None,
        }],
    }
