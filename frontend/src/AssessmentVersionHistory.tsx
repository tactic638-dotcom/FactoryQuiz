import { useState } from 'react'
import { difficultyLabels, type Difficulty } from './difficulty'

type VersionQuestion = {
  question_id: string
  text: string
  options?: { id: string; text: string }[]
  correct_option_id?: string | null
  explanation?: string | null
  difficulty?: Difficulty | null
}

export type AssessmentVersion = {
  number: number
  created_at: string
  restored_from?: number | null
  adaptation?: { topic: string; question_limit: number } | null
  title: string
  questions: VersionQuestion[]
}

function signature(question: VersionQuestion) {
  return JSON.stringify([question.text, question.options ?? [], question.correct_option_id,
    question.explanation, question.difficulty ?? 'medium'])
}

function QuestionVersion({ question }: { question?: VersionQuestion }) {
  if (!question) return <p>Вопрос отсутствует</p>
  return (
    <div>
      <strong>{question.text}</strong>
      {question.difficulty && <p>Уровень: {difficultyLabels[question.difficulty]}</p>}
      {!!question.options?.length && <ul>
        {question.options.map((option) => (
          <li key={option.id}>{option.text}{option.id === question.correct_option_id && ' · правильный ответ'}</li>
        ))}
      </ul>}
      {question.explanation && <p>{question.explanation}</p>}
    </div>
  )
}

export default function AssessmentVersionHistory({
  versions, onClose, onRestore, busy,
}: { versions: AssessmentVersion[]; onClose: () => void; onRestore: (number: number) => void; busy: boolean }) {
  const [beforeNumber, setBeforeNumber] = useState(versions[1]?.number ?? versions[0]?.number)
  const [afterNumber, setAfterNumber] = useState(versions[0]?.number)
  const before = versions.find((version) => version.number === beforeNumber)
  const after = versions.find((version) => version.number === afterNumber)
  const beforeQuestions = new Map(before?.questions.map((question) => [question.question_id, question]))
  const afterQuestions = new Map(after?.questions.map((question) => [question.question_id, question]))
  const ids = new Set([...beforeQuestions.keys(), ...afterQuestions.keys()])
  const changes = [...ids].filter((id) => {
    const old = beforeQuestions.get(id)
    const next = afterQuestions.get(id)
    return !old || !next || signature(old) !== signature(next)
  })

  return (
    <section className="panel content-panel" aria-label="История версий">
      <button type="button" className="secondary" onClick={onClose}>К редактированию</button>
      <h1>История версий</h1>
      {versions.length <= 1 && <p>Пока сохранена только одна версия.</p>}
      <div className="version-columns">
        {([
          ['Исходная версия', beforeNumber, setBeforeNumber],
          ['Версия для сравнения', afterNumber, setAfterNumber],
        ] as const).map(([label, number, onChange]) => (
          <label key={label}>{label}
            <select value={number} onChange={(event) => onChange(Number(event.target.value))}>
              {versions.map((version) => (
                <option key={version.number} value={version.number}>
                  Версия {version.number} · {new Date(version.created_at).toLocaleString('ru-RU')}
                  {version.restored_from != null && ` · восстановлена из версии ${version.restored_from}`}
                </option>
              ))}
            </select>
          </label>
        ))}
      </div>
      {before && before.number < versions[0].number && (
        <button type="button" disabled={busy} onClick={() => onRestore(before.number)}>
          Восстановить версию {before.number} как новую
        </button>
      )}
      {before?.title !== after?.title && <div className="version-columns">
        <p>Прежнее название: {before?.title}</p><p>Новое название: {after?.title}</p>
      </div>}
      {JSON.stringify(before?.adaptation) !== JSON.stringify(after?.adaptation) && (
        <div className="version-columns">
          {[before, after].map((version, index) => <p key={index}>
            Версия {version?.number}: {version?.adaptation
              ? `${version.adaptation.topic}, вопросов за попытку: ${version.adaptation.question_limit}`
              : 'без адаптации'}
          </p>)}
        </div>
      )}
      {!changes.length && versions.length > 1 && <p>Вопросы и варианты совпадают.</p>}
      {changes.map((id) => (
        <article className="question-source" key={id}>
          <h2>{!beforeQuestions.has(id) ? 'Добавлен вопрос' : !afterQuestions.has(id) ? 'Удалён вопрос' : 'Изменён вопрос'}</h2>
          <div className="version-columns">
            <section aria-label={`Версия ${beforeNumber}`}>
              <p>Версия {beforeNumber}</p>
              <QuestionVersion question={beforeQuestions.get(id)} />
            </section>
            <section aria-label={`Версия ${afterNumber}`}>
              <p>Версия {afterNumber}</p>
              <QuestionVersion question={afterQuestions.get(id)} />
            </section>
          </div>
        </article>
      ))}
    </section>
  )
}
