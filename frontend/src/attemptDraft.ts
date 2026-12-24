export type Answers = Record<string, string>

export function draftKey(userId: string, attemptId: string) {
  return `factoryquiz:attempt:v1:${userId}:${attemptId}`
}

export function readDraft(storage: Storage, key: string): Answers {
  const raw = storage.getItem(key)
  if (raw === null) return {}

  let value: unknown
  try {
    value = JSON.parse(raw)
  } catch {
    return {}
  }

  if (value === null || typeof value !== 'object' || Array.isArray(value)) return {}

  return Object.fromEntries(
    Object.entries(value).filter((entry): entry is [string, string] => typeof entry[1] === 'string'),
  )
}

export function writeDraft(storage: Storage, key: string, answers: Answers) {
  storage.setItem(key, JSON.stringify(answers))
}
