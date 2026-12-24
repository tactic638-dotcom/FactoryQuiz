import QuestionImage, { type ImageReference } from './QuestionImage'

export type AssessmentResult = {
  attempt_id: string
  title: string
  kind: 'quiz' | 'poll'
  submitted_at: string
  graded_count: number
  correct_count: number
  version_number?: number | null
  answers: {
    question: string
    answer: string
    correct: boolean | null
    image?: ImageReference | null
    correct_answer?: string | null
    explanation?: string | null
    sources?: { url: string; title?: string; quote?: string }[]
  }[]
}

function summary(result: AssessmentResult) {
  if (result.kind === 'poll') return `Ответов сохранено: ${result.answers.length}`
  if (!result.graded_count) return 'Квиз без автоматической оценки'
  return `Правильных ответов: ${result.correct_count} из ${result.graded_count}`
}

export default function AssessmentResults({
  result, history, onSelect, onClose,
}: {
  result: AssessmentResult | null
  history: AssessmentResult[] | null
  onSelect: (result: AssessmentResult | null) => void
  onClose: () => void
}) {
  return (
    <section className="panel content-panel">
      <button type="button" className="secondary"
        onClick={() => result && history ? onSelect(null) : onClose()}>
        {result && history ? 'К результатам' : 'К списку'}
      </button>
      {result ? (
        <>
          <div>
            <p className="type-label">{result.kind === 'quiz' ? 'Результат квиза' : 'Результат опроса'}</p>
            <h1>{result.title}</h1>
            <p className="score-pill">{summary(result)}</p>
            <p>{result.version_number == null ? 'Версия не зафиксирована' : `Версия ${result.version_number}`}</p>
            <time dateTime={result.submitted_at}>{new Date(result.submitted_at).toLocaleString('ru-RU')}</time>
          </div>
          <ul className="result-answers">
            {result.answers.map(({ question, answer, correct, image, correct_answer, explanation, sources }, index) => (
              <li key={index}>
                <strong>{question}</strong>
                {image && <QuestionImage image={image} />}
                <p>{answer}</p>
                {correct !== null && <span className={`answer-mark ${correct ? 'correct' : 'incorrect'}`}>{correct ? 'Верно' : 'Неверно'}</span>}
                {correct_answer && <p>Правильный ответ: {correct_answer}</p>}
                {image?.caption && <p>Исходная подпись: {image.caption}</p>}
                {explanation && <p>{explanation}</p>}
                {!!sources?.length && <div className="question-source" role="group" aria-label={`Источник вопроса ${index + 1}`}>
                  <strong>{sources.some((source) => source.quote) ? 'Цитата из источника' : 'Материал по теме вопроса'}</strong>
                  {sources.map(({ url, title, quote }, position) => (
                    <div key={`${url}:${position}`}>
                      {quote && <blockquote>{quote}</blockquote>}
                      <a href={url} target="_blank" rel="noreferrer">{title ?? 'Открыть источник'}</a>
                    </div>
                  ))}
                </div>}
              </li>
            ))}
          </ul>
        </>
      ) : (
        <>
          <h1>Мои результаты</h1>
          {!history?.length && <div className="empty-state">
            <span aria-hidden="true">◇</span>
            <h2>У вас пока нет завершённых прохождений</h2>
            <p>Пройдите квиз или опрос, чтобы сохранить первый результат.</p>
          </div>}
          {history?.map((item) => (
            <button type="button" className="secondary" key={item.attempt_id} onClick={() => onSelect(item)}>
              {item.title} · {summary(item)} · {item.version_number == null ? 'Версия не зафиксирована' : `Версия ${item.version_number}`} · {new Date(item.submitted_at).toLocaleString('ru-RU')}
            </button>
          ))}
        </>
      )}
    </section>
  )
}
