import { createRequire } from 'node:module'
import { join } from 'node:path'
import { readFile } from 'node:fs/promises'
import assert from 'node:assert/strict'

const require = createRequire(join(process.env.PIPELINE_BROWSER_MODULES, 'entry.cjs'))
const { chromium } = require('playwright-core')
const record = JSON.parse(await readFile(process.argv[2], 'utf8'))
const browser = await chromium.launch({ channel: 'msedge', headless: true })
try {
  const page = await browser.newPage()
  await page.goto(process.env.PIPELINE_FRONTEND_URL)
  async function login(role) {
    await page.getByLabel('Имя пользователя').fill(process.env[`PIPELINE_${role}_USER`])
    await page.getByLabel('Пароль').fill(process.env[`PIPELINE_${role}_PASSWORD`])
    await page.getByRole('button', { name: 'Войти', exact: true }).click()
    await page.getByRole('heading', { name: 'Квизы и опросы' }).waitFor()
  }
  await login('ADMIN')
  await page.getByRole('button', { name: 'Черновики', exact: true }).click()
  const listed = page.waitForResponse(r => r.url().endsWith('/api/admin/drafts'))
  await page.getByRole('button', { name: 'Загрузить черновики' }).click()
  const catalog = await (await listed).json()
  const draft = catalog.find(item => item.id === record.drafts.quiz)
  assert.ok(draft, 'new draft listed')
  const draftIndex = catalog.filter(item => item.kind === 'quiz' && item.payload.title === draft.payload.title)
    .findIndex(item => item.id === draft.id)
  await page.getByRole('button', { name: 'Квиз · ' + draft.payload.title, exact: true }).nth(draftIndex).click()
  await page.getByRole('heading', { name: 'Опубликованный квиз' }).waitFor()
  const questionSource = page.getByRole('group', { name: 'Источник вопроса 1' })
  assert.equal(await questionSource.getByRole('link').first().getAttribute('href'), draft.source_url)

  await page.getByRole('button', { name: 'Выйти' }).click()
  await login('USER')
  const title = record.titles?.poll ?? ('Pipeline poll ' + record.article_id)
  await page.getByRole('button', { name: 'Открыть: ' + title, exact: true }).click()
  await page.getByRole('heading', { name: title, exact: true }).waitFor()
  const select = page.locator('textarea, select').first()
  await select.selectOption({ index: 1 })
  const value = await select.inputValue()
  await page.reload()
  await login('USER')
  await page.getByRole('button', { name: 'Открыть: ' + title, exact: true }).click()
  assert.equal(await page.locator('textarea, select').first().inputValue(), value)
  for (const option of await page.getByRole('combobox').all()) await option.selectOption({ index: 1 })
  await page.route('**/attempts/*/submit', route => route.fulfill({
    status: 503,
    json: { detail: 'Временный сбой проверки' },
  }), { times: 1 })
  await page.getByRole('button', { name: 'Отправить ответы' }).click()
  await page.getByText('Временный сбой проверки', { exact: true }).waitFor()
  assert.equal(await page.evaluate(() => Object.keys(localStorage).filter(key => key.startsWith('factoryquiz:attempt:')).length), 1)
  await page.getByRole('button', { name: 'Отправить ответы' }).click()
  await page.getByRole('status').filter({ hasText: 'Ответы отправлены.' }).waitFor()
  await page.getByText('Результат опроса', { exact: true }).waitFor()
  assert.equal(await page.evaluate(() => Object.keys(localStorage).filter(key => key.startsWith('factoryquiz:attempt:')).length), 0)
  await page.getByRole('button', { name: 'К списку', exact: true }).click()
  await page.getByRole('button', { name: 'Мои результаты', exact: true }).click()
  await page.getByRole('heading', { name: 'Мои результаты', exact: true }).waitFor()
  await page.getByRole('button', { name: new RegExp(title) }).first().click()
  await page.getByText('Результат опроса', { exact: true }).waitFor()
  console.log('Edge: draft source, idempotent publishing, localStorage, retry, result and history passed')
} finally {
  await browser.close()
}
