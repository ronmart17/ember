import { expect, type Page, test } from '@playwright/test'

let problems: string[]

test.beforeEach(({ page }) => {
  problems = []
  page.on('console', (m) => ['error', 'warning'].includes(m.type()) && problems.push(m.text()))
  page.on('pageerror', (e) => problems.push(e.message))
})

async function expectClean(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0)
  expect(problems).toEqual([])
}

async function chooseTeam(page: Page, label: string, name: string) {
  await page.getByRole('button', { name: label }).click()
  await page.getByPlaceholder('Search teams').fill(name)
  await page.getByRole('option', { name }).click()
}

test('setup to scouting to our pool', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText(/Demo data up to patch \d/)).toBeVisible()
  await expect(page.getByRole('heading', { name: /What moved on patch/ })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Choose both teams' })).toBeDisabled()
  await chooseTeam(page, 'Our team', 'Phoenix Rising')
  await chooseTeam(page, 'Opponent', 'Dire Wolves')
  await expect(page.getByRole('region', { name: 'Head to head' })).toContainText(/Last meeting|have not met/)
  await expectClean(page)
  await page.getByRole('button', { name: 'Build war plan' }).click()

  await expect(page.getByRole('heading', { name: 'Dire Wolves', level: 1 })).toBeVisible()
  const players = page.getByRole('region', { name: 'Players' }).locator('tbody')
  await expect(players).toHaveCount(5)
  const favouriteName = players.first().locator('.highlight')

  // Burning the favourite removes it from the prediction
  const favourite = await favouriteName.innerText()
  await page.getByRole('button', { name: 'Add champion' }).click()
  await page.getByPlaceholder('Search champions').fill(favourite)
  await page.getByRole('option', { name: favourite, exact: true }).click()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: `Remove ${favourite}` })).toBeVisible()
  await expect(favouriteName).not.toHaveText(favourite)
  await expect(players.first().getByText('These 5 cover')).toBeVisible()
  await expect(players.first().getByText(`${favourite} gone: `)).toBeVisible()
  await expectClean(page)

  await page.getByRole('link', { name: 'Our pool' }).click()
  await expect(page.getByRole('heading', { name: 'Phoenix Rising', level: 1 })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('region', { name: 'Players' }).locator('tbody')).toHaveCount(5)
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
  await expect(page.getByRole('region', { name: 'Players' }).locator('tbody')).toHaveCount(5)
})

test('dates are typed in US format', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('From date', { exact: true }).fill('3/1/2026')
  await page.getByLabel('To date', { exact: true }).fill('02/30/2026')
  await expect(page.getByLabel('To date', { exact: true })).toHaveAttribute('aria-invalid', 'true')
  await page.getByLabel('To date', { exact: true }).fill('1/31/2026')
  await expect(page.getByRole('alert')).toHaveText('The start date is after the end date.')
  await page.getByLabel('To date', { exact: true }).fill('')
  await page.getByRole('button', { name: 'Use all games' }).click()
  await expect(page.getByLabel('From date', { exact: true })).toHaveValue('')
})

test('prints the sheet without controls', async ({ page }) => {
  await page.goto('/scout/SYN-T02')
  await expect(page.getByRole('button', { name: 'Print scouting sheet' })).toBeEnabled()
  await page.emulateMedia({ media: 'print' })
  await expect(page.getByRole('heading', { name: 'Dire Wolves', level: 1 })).toBeVisible()
  await expect(page.getByRole('navigation')).toBeHidden()
  await expect(page.getByText('Print scouting sheet')).toBeHidden()
})
