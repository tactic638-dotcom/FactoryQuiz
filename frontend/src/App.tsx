import { useState, type FormEvent } from 'react'
import { draftKey, readDraft, writeDraft, type Answers } from './attemptDraft'
import DraftEditor, { type Draft } from './DraftEditor'
import { difficultyLabels, type Difficulty } from './difficulty'
import AssessmentResults, { type AssessmentResult } from './AssessmentResults'
import QuestionImage, { type ImageReference } from './QuestionImage'
import './App.css'

type Account = { username: string; is_admin: boolean }
type QuizOrPoll = { id: string; title: string }
type Question = { id: string; text: string }
type Attempt = {
  id: string
  user_id: string
  quiz_id: string | null
  poll_id: string | null
  submitted_at: string | null
}
type Selection = { kind: 'quizzes' | 'polls'; item: QuizOrPoll }
type Option = { id: string; text: string }
type ActiveAttempt = {
  key: string
  title: string
  attempt: Attempt
  questions: Question[]
  options: Record<string, Option[]>
  images: Record<string, ImageReference>
  difficulty?: Difficulty | null
}
type Profile = { topic: string; level: Difficulty; answers: number; window: number }

class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function api<T>(path: string, token?: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: body === undefined ? 'GET' : 'POST',
    headers: {
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  })

  if (!response.ok) {
    const data = await response.json().catch(() => null)
    throw new ApiError(response.status, typeof data?.detail === 'string' ? data.detail : `Ошибка API (${response.status})`)
  }

  return response.json() as Promise<T>
}

function App() {
  const [token, setToken] = useState('')
  const [registering, setRegistering] = useState(false)
  const [registrationRole, setRegistrationRole] = useState<'user' | 'admin'>('user')
  const [account, setAccount] = useState<Account | null>(null)
  const [authoring, setAuthoring] = useState(false)
  const [draftsOpen, setDraftsOpen] = useState(false)
  const [editing, setEditing] = useState<Draft | null>(null)
  const [profiles, setProfiles] = useState<Profile[] | null>(null)
  const [questionCount, setQuestionCount] = useState(1)
  const [catalog, setCatalog] = useState<Selection[]>([])
  const [active, setActive] = useState<ActiveAttempt | null>(null)
  const [history, setHistory] = useState<AssessmentResult[] | null>(null)
  const [result, setResult] = useState<AssessmentResult | null>(null)
  const [answers, setAnswers] = useState<Answers>({})
  const [error, setError] = useState('')
  const [storageError, setStorageError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [catalogUnavailable, setCatalogUnavailable] = useState(false)
  const answeredCount = active?.questions.filter(({ id }) => answers[id]?.trim()).length ?? 0

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await action()
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Не удалось выполнить запрос')
    } finally {
      setBusy(false)
    }
  }

  function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void run(async () => {
      const credentials = {
        username: form.get('username'),
        password: form.get('password'),
      }
      if (registering) {
        await api('/auth/register', undefined, {
          ...credentials, role: registrationRole,
          ...(registrationRole === 'admin' ? { invite_code: form.get('invite_code') } : {}),
        })
        setRegistering(false)
        setRegistrationRole('user')
      }
      const session = await api<{ access_token: string }>('/auth/login', undefined, credentials)
      const profile = await api<Account>('/auth/me', session.access_token)
      setAccount(profile)
      setToken(session.access_token)
      await loadCatalog(session.access_token)
    })
  }

  async function loadCatalog(accessToken: string) {
    const kinds = ['quizzes', 'polls'] as const
    const results = await Promise.allSettled(kinds.map(async (kind) =>
      (await api<QuizOrPoll[]>(`/${kind}`, accessToken)).map((item) => ({ kind, item })),
    ))
    setCatalog(results.flatMap((result) => result.status === 'fulfilled' ? result.value : []))
    const failed = results.some((result) => result.status === 'rejected' &&
      !(result.reason instanceof ApiError && result.reason.status === 403))
    setCatalogUnavailable(failed)
    if (failed) throw new Error('Не удалось полностью загрузить каталог. Попробуйте обновить список.')
  }

  function createAssessment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const title = String(form.get('title')).trim()
    const questions = form.getAll('question').map((value) => String(value).trim())
    if (!title || questions.some((question) => !question)) {
      setError('Введите название и заполните все вопросы.')
      return
    }

    void run(async () => {
      const kind = form.get('kind') === 'poll' ? 'poll' : 'quiz'
      const item = await api<QuizOrPoll>('/admin/assessments', token, { kind, title, questions })
      setCatalog((previous) => [...previous, { kind: kind === 'quiz' ? 'quizzes' : 'polls', item }])
      setAuthoring(false)
      setQuestionCount(1)
      setNotice('Материал опубликован.')
    })
  }

  function open({ kind, item }: Selection, startNew = false) {
    void run(async () => {
      const attempts = await api<Attempt[]>('/attempts', token)

      const field = kind === 'quizzes' ? 'quiz_id' : 'poll_id'
      const matching = attempts.filter((attempt) => attempt[field] === item.id)
      const hasDraft = (attempt: Attempt) => {
        try {
          return localStorage.getItem(draftKey(attempt.user_id, attempt.id)) !== null
        } catch {
          return false
        }
      }
      const unfinished = matching.filter((attempt) => !attempt.submitted_at)
      const attempt = (startNew ? undefined : unfinished.find(hasDraft) ?? unfinished[0])
        ?? await api<Attempt>('/attempts', token, { [field]: item.id })

      const key = draftKey(attempt.user_id, attempt.id)
      setStorageError('')
      try {
        for (const previous of matching) {
          if (previous.submitted_at) localStorage.removeItem(draftKey(previous.user_id, previous.id))
        }
        setAnswers(readDraft(localStorage, key))
      } catch {
        setAnswers({})
        setStorageError('Локальное хранилище недоступно. Ответы могут потеряться при перезагрузке.')
      }

      const form = await api<Pick<ActiveAttempt, 'title' | 'questions' | 'options' | 'images' | 'difficulty'>>(
        `/attempts/${attempt.id}/form`, token,
      )
      if (!form.questions.length) throw new Error('В этом прохождении пока нет вопросов')
      setActive({ key, attempt, ...form })
    })
  }

  function changeAnswer(questionId: string, value: string) {
    if (!active) return
    const next = { ...answers, [questionId]: value }
    setAnswers(next)

    try {
      writeDraft(localStorage, active.key, next)
      setStorageError('')
    } catch {
      setStorageError('Последнее изменение не удалось сохранить в браузере.')
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!active) return
    const payload = active.questions.map(({ id }) => ({ question_id: id, value: answers[id]?.trim() ?? '' }))
    if (payload.some(({ value }) => !value)) {
      setError('Ответьте на все вопросы.')
      return
    }

    void run(async () => {
      const path = `/attempts/${active.attempt.id}`
      try {
        await api<Attempt>(`${path}/submit`, token, { answers: payload })
      } catch (failure) {
        if (!(failure instanceof ApiError) || failure.status !== 409) throw failure
        const saved = await api<Attempt>(path, token)
        if (!saved.submitted_at) throw failure
        setNotice('Это прохождение уже завершено.')
      }
      try {
        localStorage.removeItem(active.key)
        setStorageError('')
      } catch {
        setStorageError('Ответы отправлены, но локальный черновик не удалось удалить.')
      }
      setActive(null)
      setAnswers({})
      setNotice((previous) => previous || 'Ответы отправлены.')
      setResult(await api<AssessmentResult>(`${path}/result`, token))
    })
  }

  return (
    <main className={token ? 'workspace' : 'workspace sign-in'}>
      <header className="workspace-header">
        <a className="brand" href="/" aria-label="FactoryQuiz, главная">
          <span aria-hidden="true">FQ</span> FactoryQuiz
        </a>
        {account && <div className="account">
          <span>{account.username}</span>
          <button type="button" className="secondary" disabled={busy} onClick={() => {
            setToken('')
            setAccount(null)
            setCatalog([])
            setCatalogUnavailable(false)
            setAuthoring(false)
            setDraftsOpen(false)
            setEditing(null)
            setProfiles(null)
            setQuestionCount(1)
            setActive(null)
            setHistory(null)
            setResult(null)
            setAnswers({})
            setError('')
            setStorageError('')
            setNotice('')
          }}>Выйти</button>
        </div>}
      </header>

      {busy && <div className="message loading" role="status"><span className="spinner" aria-hidden="true" /> Загрузка…</div>}
      {error && <div className="message error" role="alert"><strong>Не удалось выполнить запрос</strong><p>{error}</p></div>}
      {storageError && <p className="message error" role="alert">{storageError}</p>}
      {notice && <p className="message" role="status">{notice}</p>}
      {!token ? (
        <form className="panel login-panel" onSubmit={login}>
          <div><h1>{registering ? 'Регистрация' : 'Вход в аккаунт'}</h1>
            <p>{registering ? 'Выберите роль и создайте аккаунт.' : 'Войдите, чтобы открыть квизы и опросы.'}</p>
          </div>
          <label>Имя пользователя<input name="username" autoComplete="username" required /></label>
          <label>Пароль<input name="password" type="password" autoComplete={registering ? 'new-password' : 'current-password'}
            minLength={registering ? 12 : undefined} maxLength={128} required /></label>
          {registering && <>
            <p>Пароль должен содержать не менее 12 символов.</p>
            <div className="form-field"><label htmlFor="registration-role">Роль</label><select id="registration-role"
              value={registrationRole} onChange={(event) =>
              setRegistrationRole(event.target.value === 'admin' ? 'admin' : 'user')}>
              <option value="user">Пользователь</option>
              <option value="admin">Администратор</option>
            </select></div>
            {registrationRole === 'admin' && <label>Код приглашения
              <input name="invite_code" type="password" maxLength={256} required />
            </label>}
          </>}
          <button disabled={busy}>{registering ? 'Создать аккаунт' : 'Войти'}</button>
          <button type="button" className="secondary" disabled={busy} onClick={() => {
            setRegistering(!registering)
            setRegistrationRole('user')
            setError('')
          }}>{registering ? 'Уже есть аккаунт? Войти' : 'Зарегистрироваться'}</button>
        </form>
      ) : profiles ? (
        <section className="panel content-panel">
          <button type="button" className="secondary" onClick={() => setProfiles(null)}>К списку</button>
          <h1>Моя сложность</h1>
          {!profiles.length && <p>Уровень появится после начала адаптивного квиза.</p>}
          {profiles.map((profile) => (
            <article className="question-source" key={profile.topic}>
              <strong>{profile.topic}</strong>
              <p>{difficultyLabels[profile.level]} · учтено {profile.answers} из {profile.window} ответов</p>
              <button type="button" className="secondary" disabled={busy}
                aria-label={`Сбросить адаптацию: ${profile.topic}`}
                onClick={() => void run(async () => {
                  const reset = await api<Profile>('/adaptation/reset', token, { topic: profile.topic })
                  setProfiles((previous) => previous?.map((row) => row.topic === reset.topic ? reset : row) ?? [])
                })}>Сбросить адаптацию</button>
            </article>
          ))}
        </section>
      ) : result || history ? (
        <AssessmentResults result={result} history={history} onSelect={setResult} onClose={() => {
          setHistory(null)
          setResult(null)
          setNotice('')
        }} />
      ) : active ? (
        <form className="panel content-panel" onSubmit={submit}>
          <button type="button" className="secondary" disabled={busy} onClick={() => {
            setActive(null)
            setError('')
            setStorageError('')
          }}>К списку</button>
          <div>
            <h1>{active.title}</h1>
            {active.difficulty && <p>Уровень: {difficultyLabels[active.difficulty]}</p>}
            <p id="attempt-progress">Заполнено {answeredCount} из {active.questions.length}</p>
            <progress aria-labelledby="attempt-progress" value={answeredCount} max={active.questions.length} />
          </div>
          {active.questions.map((question, index) => (
            <div className="form-field play-question" key={question.id}>
              <label htmlFor={`answer-${question.id}`}><span className="question-number">Вопрос {index + 1}</span>{question.text}</label>
              {active.images[question.id] && <QuestionImage image={active.images[question.id]} />}
              {active.options[question.id] ? (
                <select id={`answer-${question.id}`} required disabled={busy} value={answers[question.id] ?? ''}
                  onChange={(event) => changeAnswer(question.id, event.target.value)}>
                  <option value="" disabled>Выберите ответ</option>
                  {active.options[question.id].map((option) => <option key={option.id} value={option.id}>{option.text}</option>)}
                </select>
              ) : (
                <textarea id={`answer-${question.id}`} required maxLength={4000} disabled={busy}
                  value={answers[question.id] ?? ''} onChange={(event) => changeAnswer(question.id, event.target.value)} />
              )}
            </div>
          ))}
          <button disabled={busy}>Отправить ответы</button>
        </form>
      ) : draftsOpen || editing ? (
        <DraftEditor token={token} api={api} busy={busy} run={run} editing={editing ?? undefined}
          onClose={() => { setDraftsOpen(false); setEditing(null); setError('') }}
          onPublished={async () => {
            setDraftsOpen(false)
            setEditing(null)
            setNotice(editing ? 'Изменения сохранены.' : 'Материал опубликован.')
            await loadCatalog(token)
          }} />
      ) : authoring ? (
        <form className="panel content-panel" onSubmit={createAssessment}>
          <button type="button" className="secondary" disabled={busy} onClick={() => {
            setAuthoring(false)
            setQuestionCount(1)
            setError('')
          }}>К списку</button>
          <h1>Создание квиза или опроса</h1>
          <div className="form-field"><label htmlFor="assessment-kind">Тип</label><select id="assessment-kind" name="kind"><option value="quiz">Квиз</option><option value="poll">Опрос</option></select></div>
          <label>Название<input name="title" required maxLength={255} /></label>
          {Array.from({ length: questionCount }, (_, index) => (
            <label key={index}>Вопрос {index + 1}<textarea name="question" required maxLength={4000} /></label>
          ))}
          <div className="actions">
            <button type="button" className="secondary" disabled={busy || questionCount >= 30}
              onClick={() => setQuestionCount((count) => count + 1)}>Добавить вопрос</button>
            {questionCount > 1 && <button type="button" className="secondary" disabled={busy}
              onClick={() => setQuestionCount((count) => count - 1)}>Убрать последний</button>}
            <button disabled={busy}>Опубликовать</button>
          </div>
        </form>
      ) : (
        <section className="catalog" aria-label="Квизы и опросы" aria-busy={busy}>
          <div className="catalog-heading">
            <div><h1>Квизы и опросы</h1><p>Выберите тему и начните прохождение.</p></div>
            <div className="actions">
            <button type="button" className="secondary" disabled={busy}
              onClick={() => void run(() => loadCatalog(token))}>Обновить список</button>
            <button type="button" className="secondary" disabled={busy}
              onClick={() => void run(async () => setHistory(await api<AssessmentResult[]>('/attempts/results', token)))}>
              Мои результаты
            </button>
            <button type="button" className="secondary" disabled={busy}
              onClick={() => void run(async () => setProfiles(await api<Profile[]>('/adaptation', token)))}>
              Моя сложность
            </button>
            {account?.is_admin && <button type="button" className="secondary" disabled={busy} onClick={() => {
              setDraftsOpen(true)
              setError('')
              setNotice('')
            }}>Черновики</button>}
            {account?.is_admin && <button type="button" disabled={busy} onClick={() => {
              setAuthoring(true)
              setError('')
              setNotice('')
            }}>Создать квиз или опрос</button>}
            </div>
          </div>
          {!catalog.length && !busy && !catalogUnavailable && <div className="empty-state">
            <span aria-hidden="true">◇</span>
            <h2>Пока нет доступных квизов и опросов</h2>
            <p>Опубликованные материалы появятся здесь.</p>
          </div>}
          <div className="catalog-grid">
            {catalog.map((selection) => (
              <article className={`catalog-card ${selection.kind}`} key={`${selection.kind}:${selection.item.id}`}>
                <p className="type-label"><span aria-hidden="true">{selection.kind === 'quizzes' ? '✦' : '▥'}</span> {selection.kind === 'quizzes' ? 'Квиз' : 'Опрос'}</p>
                <h2>{selection.item.title}</h2>
                <button type="button" className="secondary" disabled={busy}
                  aria-label={`Открыть: ${selection.item.title}`}
                  onClick={() => open(selection)}>Открыть <span aria-hidden="true">→</span></button>
                <button type="button" className="secondary" disabled={busy}
                  aria-label={`Начать заново: ${selection.item.title}`}
                  onClick={() => open(selection, true)}>Начать заново</button>
                {account?.is_admin && <button type="button" className="secondary" disabled={busy}
                  aria-label={`Редактировать: ${selection.item.title}`}
                  onClick={() => void run(async () => {
                    const kind = selection.kind === 'quizzes' ? 'quiz' : 'poll'
                    const payload = await api<Draft['payload'] & { source_url?: string }>(
                      `/admin/assessments/${kind}/${selection.item.id}`, token,
                    )
                    setEditing({
                      id: selection.item.id, kind, source_url: payload.source_url,
                      source_title: payload.source_url, payload: {
                        title: payload.title, questions: payload.questions, adaptation: payload.adaptation,
                        photo_collection: payload.photo_collection,
                      },
                    })
                  })}>Редактировать</button>}
              </article>
            ))}
          </div>
        </section>
      )}
    </main>
  )
}

export default App
