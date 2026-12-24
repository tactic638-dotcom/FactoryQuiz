import { useState } from 'react'
import QuestionImage, { type ImageReference } from './QuestionImage'

export type AvailablePhoto = {
  id: string
  file_id: number
  title: string
  caption: string | null
  image: ImageReference
}

export default function PhotoQuizBuilder({ photos, busy, onClose, onCreate }: {
  photos: AvailablePhoto[]
  busy: boolean
  onClose: () => void
  onCreate: (ids: string[]) => void
}) {
  const [selected, setSelected] = useState<AvailablePhoto[]>([])
  return (
    <section className="panel content-panel" aria-label="Сборка фотоквиза">
      <button type="button" className="secondary" disabled={busy} onClick={onClose}>К черновикам</button>
      <h1>Собрать фотоквиз</h1>
      <p>Выберите от 5 до 10 разных фотографий. На каждую фотографию будет один вопрос.</p>
      <p role="status">Выбрано {selected.length} из 10</p>
      {photos.length < 5 && <p>Для сборки пока недостаточно фотографий.</p>}
      <div className="photo-picker">
        {photos.map((photo) => {
          const checked = selected.some((item) => item.file_id === photo.file_id)
          return (
            <article key={photo.file_id} className="question-source">
              <label><span><input type="checkbox" checked={checked}
                disabled={busy || !checked && selected.length >= 10}
                onChange={(event) => {
                  const include = event.target.checked
                  setSelected((previous) => include ? [...previous, photo] : previous.filter((item) => item.file_id !== photo.file_id))
                }} /> {photo.title}</span></label>
              <QuestionImage image={photo.image} />
              {photo.caption && <p>{photo.caption}</p>}
            </article>
          )
        })}
      </div>
      <button type="button" disabled={busy || selected.length < 5}
        onClick={() => onCreate(selected.map((photo) => photo.id))}>Проверить вопросы и ответы</button>
    </section>
  )
}
