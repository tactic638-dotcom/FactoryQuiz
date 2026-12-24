export type ImageReference = {
  id: string
  author: string
  license: string
  license_url: string
  source_url?: string
  caption?: string | null
}

export default function QuestionImage({ image }: { image: ImageReference }) {
  return (
    <figure className="question-image">
      <img src={`/api/media/${encodeURIComponent(image.id)}`} alt="Фотография к вопросу" />
      <figcaption>
        {image.author} · <a href={image.license_url} target="_blank" rel="noreferrer">{image.license}</a>
        {image.source_url && <> · <a href={image.source_url} target="_blank" rel="noreferrer">Источник фотографии</a></>}
      </figcaption>
    </figure>
  )
}
