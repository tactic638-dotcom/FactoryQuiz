import { useState, type FormEvent } from 'react'
import QuestionImage, { type ImageReference } from './QuestionImage'
import AssessmentVersionHistory, { type AssessmentVersion } from './AssessmentVersionHistory'
import { difficultyLabels, type Difficulty } from './difficulty'
import PhotoQuizBuilder, { type AvailablePhoto } from './PhotoQuizBuilder'

type Option = { id: string; text: string }
type Question = {
  question_id?: string
  editor_authored?: boolean
  difficulty?: Difficulty | null
  text: string
  options: Option[]
  correct_option_id?: string | null
  explanation?: string | null
  image?: ImageReference | null
  topic_source?: { title: string; url: string } | null
  evidence?: { chunk_id: string; source_url: string; quote: string; section_heading?: string | null }[]
}
export type Draft = {
  id: string
  kind: 'quiz' | 'poll'
  source_title?: string
  source_url?: string
  payload: { title: string; questions: Question[]; adaptation?: { topic: string; question_limit: number } | null
    photo_collection?: boolean }
}
type Api = <T>(path: string, token?: string, body?: unknown) => Promise<T>
type Props = {
  token: string
  api: Api
  busy: boolean
  run: (action: () => Promise<void>) => Promise<void>
  onClose: () => void
  onPublished: () => Promise<void>
  editing?: Draft
}

export default function DraftEditor({ token, api, busy, run, onClose, onPublished, editing }: Props) {
  const [catalog, setCatalog] = useState<Draft[] | null>(null)
  const [draft, setDraft] = useState<Draft | null>(editing ?? null)
  const [original, setOriginal] = useState<Draft['payload']['questions']>(editing?.payload.questions ?? [])
  const [published, setPublished] = useState(false)
  const [versions, setVersions] = useState<AssessmentVersion[] | null>(null)
  const [photos, setPhotos] = useState<AvailablePhoto[] | null>(null)
  const [photoAnswersReviewed, setPhotoAnswersReviewed] = useState(false)

  function updateQuestion(index: number, update: (question: Question) => Question) {
    setDraft((current) => current && {
      ...current,
      payload: {
        ...current.payload,
        questions: current.payload.questions.map((question, i) => i === index ? update(question) : question),
      },
    })
  }

  function publish(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!draft || !editing && draft.payload.photo_collection && !photoAnswersReviewed) return
    void run(async () => {
      const path = editing ? `/admin/assessments/${draft.kind}/${draft.id}` : '/admin/drafts/' + draft.id + '/publish'
      await api(path, token, !editing && draft.payload.photo_collection
        ? { ...draft.payload, photo_reviewed: photoAnswersReviewed }
        : draft.payload)
      await onPublished()
    })
  }

  function setQuestions(update: (questions: Question[]) => Question[]) {
    setDraft((current) => current && {
      ...current, payload: { ...current.payload, questions: update(current.payload.questions) },
    })
  }

  function newOption(): Option {
    return { id: crypto.randomUUID(), text: '' }
  }

  async function openDraft(selected: Draft) {
    const publication = await api<{ payload: Draft['payload'] } | null>(
      '/admin/drafts/' + selected.id + '/publication', token,
    )
    setPublished(Boolean(publication))
    const payload = publication?.payload ?? selected.payload
    setOriginal(payload.questions)
    setDraft({ ...selected, payload })
    setPhotoAnswersReviewed(false)
  }

  if (versions) return <AssessmentVersionHistory key={versions[0]?.number} versions={versions} busy={busy} onClose={() => setVersions(null)}
    onRestore={(number) => void run(async () => {
      if (!draft) return
      const base = `/admin/assessments/${draft.kind}/${draft.id}`
      const payload = await api<Draft['payload']>(`${base}/versions/${number}/restore`, token, {})
      setDraft({ ...draft, payload })
      setOriginal(payload.questions)
      setVersions(await api<AssessmentVersion[]>(`${base}/versions`, token))
    })} />

  if (!draft && photos) return <PhotoQuizBuilder photos={photos} busy={busy} onClose={() => setPhotos(null)}
    onCreate={(ids) => void run(async () => {
      await openDraft(await api<Draft>('/admin/drafts/photo-quiz', token, { image_ids: ids }))
      setPhotos(null)
    })} />

  if (!draft) {
    return (
      <section className="panel content-panel" aria-label="Черновики">
        <button type="button" className="secondary" disabled={busy} onClick={onClose}>К каталогу</button>
        <h1>Черновики</h1>
        <button type="button" className="secondary" disabled={busy}
          onClick={() => void run(async () => setPhotos(await api<AvailablePhoto[]>('/admin/drafts/photos', token)))}>
          Собрать фотоквиз
        </button>
        <button type="button" disabled={busy}
          onClick={() => void run(async () => setCatalog(await api<Draft[]>('/admin/drafts', token)))}>
          {catalog ? 'Обновить черновики' : 'Загрузить черновики'}
        </button>
        {catalog?.length === 0 && !busy && <div className="empty-state">
          <span aria-hidden="true">◇</span>
          <h2>Нет доступных черновиков</h2>
        </div>}
        {catalog?.map((row) => (
          <button type="button" className="secondary" key={row.id} disabled={busy}
            onClick={() => void run(async () => {
              await openDraft(await api<Draft>('/admin/drafts/' + row.id, token))
            })}>
            {row.kind === 'quiz' ? 'Квиз' : 'Опрос'} · {row.payload.title}
          </button>
        ))}
      </section>
    )
  }

  return (
    <form className="panel content-panel" onSubmit={publish}>
      <button type="button" className="secondary" disabled={busy} onClick={editing ? onClose : () => setDraft(null)}>
        {editing ? 'К каталогу' : 'К черновикам'}
      </button>
      <h1>{draft.kind === 'quiz'
        ? published ? 'Опубликованный квиз' : 'Редактирование квиза'
        : published ? 'Опубликованный опрос' : 'Редактирование опроса'}</h1>
      {editing && <button type="button" className="secondary" disabled={busy}
        onClick={() => void run(async () => setVersions(await api<AssessmentVersion[]>(
          `/admin/assessments/${draft.kind}/${draft.id}/versions`, token,
        )))}>История версий</button>}
      {draft.source_url && <div className="question-source">
        <strong>Исходный материал</strong>
        <a href={draft.source_url} target="_blank" rel="noreferrer">{draft.source_title}</a>
      </div>}
      <label>Название<input readOnly={published} required maxLength={255} value={draft.payload.title} onChange={(event) => {
        const title = event.target.value
        setDraft((current) => current && { ...current, payload: { ...current.payload, title } })
      }} /></label>
      {draft.kind === 'quiz' && !draft.payload.photo_collection && <fieldset className="draft-question" disabled={published || busy}>
        <legend>Адаптация сложности</legend>
        <label><span><input type="checkbox" checked={Boolean(draft.payload.adaptation)}
          onChange={(event) => {
            const adaptation = event.target.checked
              ? { topic: '', question_limit: Math.min(3, draft.payload.questions.length) }
              : null
            setDraft({ ...draft, payload: { ...draft.payload, adaptation } })
          }} /> Подбирать вопросы по уровню игрока</span></label>
        {draft.payload.adaptation && <>
          <label>Тема<input required maxLength={80} value={draft.payload.adaptation.topic} onChange={(event) => {
            const adaptation = { ...draft.payload.adaptation!, topic: event.target.value }
            setDraft({ ...draft, payload: { ...draft.payload, adaptation } })
          }} /></label>
          <label>Вопросов за прохождение<input type="number" required min={1} max={draft.payload.questions.length}
            value={draft.payload.adaptation.question_limit} onChange={(event) => {
              const adaptation = { ...draft.payload.adaptation!, question_limit: event.target.valueAsNumber }
              setDraft({ ...draft, payload: { ...draft.payload, adaptation } })
            }} /></label>
        </>}
      </fieldset>}
      {draft.payload.questions.map((question, index) => (
        <fieldset className="draft-question" key={index} disabled={published}>
          <legend>Вопрос {index + 1}</legend>
          <div className="question-source" role="group" aria-label={`Источник вопроса ${index + 1}`}>
            {question.image ? (
              <>
                <strong>Подпись к фотографии</strong>
                {(question.image.caption || original[index]?.explanation) &&
                  <blockquote>{question.image.caption || original[index]?.explanation}</blockquote>}
                <a href={question.image.source_url} target="_blank" rel="noreferrer">Страница фотографии на Wikimedia Commons</a>
              </>
            ) : question.evidence?.length ? (
              <>
                <strong>Цитаты из источника</strong>
                {question.evidence.map((reference, position) => (
                  <div key={`${reference.chunk_id}:${position}`}>
                    {reference.section_heading && <p>{reference.section_heading}</p>}
                    <blockquote>{reference.quote}</blockquote>
                    <a href={reference.source_url} target="_blank" rel="noreferrer">
                      {reference.source_url === draft.source_url ? draft.source_title : reference.source_url}
                    </a>
                  </div>
                ))}
              </>
            ) : !question.editor_authored && (question.topic_source || draft.source_url) ? (
              <>
                <strong>{draft.kind === 'poll' ? 'Материал по теме вопроса' : 'Исходный материал черновика'}</strong>
                <a href={question.topic_source?.url ?? draft.source_url} target="_blank" rel="noreferrer">
                  {question.topic_source?.title ?? draft.source_title}
                </a>
                <p>{draft.kind === 'poll' ? 'Вопрос о мнении участника. Статья задаёт тему.' : 'Для этого вопроса отдельная цитата не сохранена.'}</p>
              </>
            ) : <p>Источник для этого вопроса не указан.</p>}
          </div>
          {question.image && <QuestionImage image={question.image} />}
          <label htmlFor={`draft-question-${index}`}>Текст вопроса</label>
          <textarea id={`draft-question-${index}`} required maxLength={4000} value={question.text} onChange={(event) => {
            const text = event.target.value
            updateQuestion(index, (current) => ({ ...current, text }))
          }} />
          {question.options.map((option, position) => (
            <div className="form-field" key={option.id}><label>Вариант {position + 1}
              <input required maxLength={4000} value={option.text} onChange={(event) => {
                const text = event.target.value
                updateQuestion(index, (current) => ({
                  ...current, options: current.options.map((item) => item.id === option.id ? { ...item, text } : item),
                }))
              }} />
            </label>
              {editing && <button type="button" className="secondary" disabled={busy || question.options.length <= 2}
                aria-label={`Удалить вариант ${position + 1} вопроса ${index + 1}`}
                onClick={() => updateQuestion(index, (current) => ({
                  ...current, options: current.options.filter((item) => item.id !== option.id),
                  correct_option_id: current.correct_option_id === option.id ? null : current.correct_option_id,
                }))}>Удалить вариант</button>}
            </div>
          ))}
          {editing && <button type="button" className="secondary" disabled={busy || question.options.length >= 10}
            aria-label={`Добавить вариант к вопросу ${index + 1}`}
            onClick={() => updateQuestion(index, (current) => ({
              ...current, options: [...current.options, ...(current.options.length ? [newOption()] : [newOption(), newOption()])],
            }))}>Добавить вариант</button>}
          {draft.kind === 'quiz' && question.options.length > 0 && <>
            <label>Сложность вопроса<select value={question.difficulty ?? 'medium'} onChange={(event) => {
              const difficulty = event.target.value as Difficulty
              updateQuestion(index, (current) => ({ ...current, difficulty }))
            }}>
              {Object.entries(difficultyLabels).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
            </select></label>
            <label htmlFor={`draft-correct-${index}`}>Правильный вариант</label>
            <select id={`draft-correct-${index}`} required value={question.correct_option_id ?? ''} onChange={(event) => {
              const correct_option_id = event.target.value
              updateQuestion(index, (current) => ({ ...current, correct_option_id }))
            }}>
              <option value="" disabled>Выберите вариант</option>
              {question.options.map((option) => <option key={option.id} value={option.id}>{option.text}</option>)}
            </select>
            <label htmlFor={`draft-explanation-${index}`}>Пояснение к ответу</label>
            <textarea id={`draft-explanation-${index}`} maxLength={4000} value={question.explanation ?? ''}
              onChange={(event) => {
                const explanation = event.target.value || null
                updateQuestion(index, (current) => ({ ...current, explanation }))
              }} />
          </>}
          {editing && !draft.payload.photo_collection && <button type="button" className="secondary" disabled={busy || draft.payload.questions.length <= 1}
            aria-label={`Удалить вопрос ${index + 1}`}
            onClick={() => setQuestions((questions) => questions.filter((_, position) => index !== position))}>
            Удалить вопрос
          </button>}
        </fieldset>
      ))}
      {editing && !draft.payload.photo_collection && <button type="button" className="secondary" disabled={busy || draft.payload.questions.length >= 30}
        onClick={() => setQuestions((questions) => [...questions, {
          text: '', editor_authored: true, options: draft.source_url ? [newOption(), newOption()] : [],
        }])}>Добавить вопрос</button>}
      {!published && !editing && draft.payload.photo_collection && <label>
        <span><input type="checkbox" checked={photoAnswersReviewed}
          onChange={(event) => setPhotoAnswersReviewed(event.target.checked)} /> Проверены ответы ко всем фотографиям</span>
      </label>}
      {!published && <button disabled={busy || (!editing && draft.payload.photo_collection && !photoAnswersReviewed)}>
        {editing ? 'Сохранить изменения' : 'Опубликовать черновик'}
      </button>}
    </form>
  )
}
