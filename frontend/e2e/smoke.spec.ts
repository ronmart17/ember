import { expect, type Page, test } from '@playwright/test'

let problems: string[]

test.beforeEach(({ page }) => {
  problems = []
  page.on('console', (m) => ['error', 'warning'].includes(m.type()) && problems.push(m.text()))
  page.on('pageerror', (e) => problems.push(e.message))
})

async function expectClean(page: Page) {
  const main = page.getByRole('main')
  expect(await main.evaluate((el) => el.scrollWidth - el.clientWidth)).toBe(0)
  expect(problems).toEqual([])
}

async function chooseTeam(page: Page, label: string, name: string) {
  await page.getByRole('button', { name: label }).click()
  await page.getByPlaceholder('Search teams').fill(name)
  await page.getByRole('option', { name }).click()
}

test('setup to scouting to our pool', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText('Demo data')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Choose both teams' })).toBeDisabled()
  await chooseTeam(page, 'Our team', 'Phoenix Rising')
  await chooseTeam(page, 'Opponent', 'Dire Wolves')
  await expectClean(page)
  await page.getByRole('button', { name: 'Build war plan' }).click()

  await expect(page.getByRole('heading', { name: 'Dire Wolves scouting report' })).toBeVisible()
  const cards = page.getByRole('article')
  await expect(cards).toHaveCount(5)
  const predictions = cards.first().getByRole('list').first().getByRole('listitem')
  await expect(predictions).toHaveCount(5)

  // Burning the favourite removes it from the prediction
  const favourite = (await predictions.first().locator('.truncate').innerText()).trim()
  await page.getByRole('button', { name: 'Add champion' }).click()
  await page.getByPlaceholder('Search champions').fill(favourite)
  await page.getByRole('option', { name: favourite, exact: true }).click()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: `Remove ${favourite}` })).toBeVisible()
  await expect(predictions.filter({ hasText: favourite })).toHaveCount(0)
  await expect(predictions).toHaveCount(5)
  await expectClean(page)

  await page.getByRole('link', { name: 'Our Pool' }).click()
  await expect(page.getByRole('heading', { name: 'Phoenix Rising champion pool' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('article')).toHaveCount(5)
  await expectClean(page)
})

test('unfinished screens are visible but disabled, credibility is reachable from the badge', async ({ page }) => {
  await page.goto('/scout/SYN-T02')
  const nav = page.getByRole('navigation', { name: 'Main' })
  await expect(nav.getByText('Coming soon')).toHaveCount(3)
  await expect(nav.getByRole('link', { name: 'Simulator' })).toHaveCount(0)
  await page.getByRole('link', { name: 'Model accuracy' }).click()
  await expect(page.getByRole('heading', { name: 'Model credibility' })).toBeVisible()
  await expectClean(page)
})

test('empty and error states', async ({ page }) => {
  await page.goto('/scout')
  await expect(page.getByText('No opponent to scout yet')).toBeVisible()
  await page.goto('/scout/not-a-team')
  await expect(page.getByText('No opponent to scout yet')).toBeVisible()
  await expectClean(page)

  await page.route('**/pools*', (route) => route.fulfill({ status: 500, body: '' }))
  await page.goto('/scout/SYN-T02')
  await expect(page.getByText('Champion pools could not be loaded')).toBeVisible()
  await page.unroute('**/pools*')
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByRole('article')).toHaveCount(5)
})
