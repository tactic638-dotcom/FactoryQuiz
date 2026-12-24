import assert from 'node:assert/strict'
import { draftKey, readDraft, writeDraft } from '../frontend/src/attemptDraft.ts'

const backing = new Map()
const storage = {
  getItem: key => backing.get(key) ?? null,
  setItem: (key, value) => backing.set(key, value),
}
const key = draftKey('user-a', 'attempt-a')
writeDraft(storage, key, { 'question-1': 'option-2' })
assert.deepEqual(readDraft(storage, key), { 'question-1': 'option-2' })
assert.deepEqual(readDraft(storage, draftKey('user-b', 'attempt-a')), {})
storage.setItem(key, '{invalid')
assert.deepEqual(readDraft(storage, key), {})
console.log('Frontend draft restored, isolated by user and tolerant of corrupt storage')
