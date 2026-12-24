import { createRequire } from 'node:module'
import { join } from 'node:path'
import { readFile } from 'node:fs/promises'
import assert from 'node:assert/strict'

const require = createRequire(join(process.env.PIPELINE_BROWSER_MODULES, 'entry.cjs'))
const { chromium } = require('playwright-core')
const [record] = JSON.parse(await readFile(process.argv[2], 'utf8'))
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
  async function loadedPhoto() {
    const photo = page.getByRole('img', { name: 'Фотография к вопросу' })
    await photo.waitFor()
    assert.ok(await photo.evaluate(async (element) => { await element.decode(); return element.naturalWidth }))
    assert.ok((await photo.getAttribute('src')).endsWith(record.id))
  }

  await login('ADMIN')
  await page.getByRole('button', { name: 'Черновики', exact: true }).click()
  await page.getByRole('button', { name: 'Загрузить черновики' }).click()
  await page.getByRole('button', { name: 'Квиз · ' + record.title, exact: true }).click()
  await loadedPhoto()
  await page.getByRole('button', { name: 'Выйти' }).click()

  await login('USER')
  await page.getByRole('button', { name: 'Открыть: ' + record.title, exact: true }).click()
  await loadedPhoto()
  assert.equal(await page.getByRole('link', { name: 'Источник фотографии' }).count(), 0)
  await page.getByRole('combobox').selectOption({ label: record.correct_label })
  await page.getByRole('button', { name: 'Отправить ответы' }).click()
  await page.getByText('Правильных ответов: 1 из 1', { exact: true }).waitFor()
  await loadedPhoto()
  await page.getByRole('link', { name: 'Источник фотографии' }).waitFor()
  await page.getByRole('button', { name: 'К списку', exact: true }).click()
  await page.getByRole('button', { name: 'Мои результаты', exact: true }).click()
  await page.getByRole('button', { name: new RegExp(record.title) }).first().click()
  await page.getByText('Правильных ответов: 1 из 1', { exact: true }).waitFor()
  console.log('Edge: photo preview, loaded quiz image, 1/1 score and saved history passed')
} finally {
  await browser.close()
}
