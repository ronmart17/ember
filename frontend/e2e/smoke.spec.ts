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

const STORED = { teamIds: { our: 'SYN-T01', opponent: 'SYN-T02' }, bestOf: 3 }
const startSeries = (page: Page) =>
  page.addInitScript((s) => {
    if (!localStorage.getItem('ember.series')) localStorage.setItem('ember.series', s)
  }, JSON.stringify(STORED))

test('simulator plans every game and answers what-ifs', async ({ page }) => {
  await startSeries(page)
  await page.goto('/simulator')
  for (const game of [1, 2, 3]) {
    const sheet = page.getByRole('region', { name: `Game ${game}`, exact: true })
    await expect(sheet.getByText('Ban', { exact: true }).first()).toBeVisible()
    await expect(sheet.getByText(game % 2 ? 'Blue side' : 'Red side')).toBeVisible()
  }
  await expect(page.getByRole('region', { name: 'Pool health' }).locator('tbody')).toHaveCount(2)
  await expect(page.getByRole('region', { name: 'Pool health' }).locator('.note')).toHaveCount(2)
  const heights = await page
    .getByRole('region', { name: /^Game \d$/ })
    .evaluateAll((sheets) => sheets.map((s) => s.getBoundingClientRect().height))
  expect(new Set(heights).size).toBe(1)
  await expectClean(page)

  await page.getByRole('button', { name: 'What if' }).click()
  const drawer = page.getByRole('region', { name: 'What if' })
  await drawer.getByRole('group', { name: 'Game', exact: true }).getByRole('button', { name: 'Game 2' }).click()
  await drawer.getByRole('button', { name: 'Choose champion' }).click()
  await page.getByRole('listbox').getByRole('option').first().click()
  const second = page.getByRole('region', { name: 'Game 2', exact: true })
  await expect(second.getByText(/What if .* picks/)).toBeVisible()
  await expect(page.getByText(/Blue figures are the change/)).toBeVisible()

  await drawer.getByRole('group', { name: 'Side in game 1' }).getByRole('button', { name: 'Red side' }).click()
  await expect(page.getByRole('region', { name: 'Game 1', exact: true }).getByText('Red side')).toBeVisible()

  await drawer.getByRole('button', { name: 'Add change' }).click()
  await page.getByRole('listbox').getByRole('option').nth(3).click()
  await expect(page.getByText(/buffed in .*, adjusted up/)).toBeVisible()
  await second.getByRole('button', { name: /Remove what-if/ }).click()
  await expect(second.getByText(/What if/)).toHaveCount(0)
  await expectClean(page)
})

async function enterGame(page: Page, game: number, winner: string) {
  await expect(page.getByRole('heading', { name: `Game ${game}`, level: 1 })).toBeVisible()
  const teams = page.getByRole('table').filter({ hasText: 'Pool left' })
  await expect(teams).toHaveCount(2) // they load separately
  for (const [team, lane] of [0, 1].flatMap((t) => [0, 1, 2, 3, 4].map((l) => [t, l]))) {
    await teams.nth(team).locator('tbody tr').nth(lane).getByRole('button').first().click()
  }
  await page.getByRole('group', { name: 'Winner' }).getByRole('button', { name: winner }).click()
  await page.getByRole('button', { name: `Cross off game ${game}` }).click()
}

test('live series crosses off, survives a reload, undoes and ends', async ({ page }) => {
  await startSeries(page)
  await page.goto('/live')
  await enterGame(page, 1, 'Phoenix Rising')
  const board = page.getByRole('region', { name: 'Burned this series' })
  await expect(board.locator('s')).toHaveCount(10)
  await expect(page.getByRole('region', { name: 'Plan for game 2' }).getByText('Ban', { exact: true }).first()).toBeVisible()
  await expectClean(page)

  await page.reload()
  await expect(board.locator('s')).toHaveCount(10)
  await page.getByRole('button', { name: 'Undo game 1' }).click()
  await expect(board.locator('s')).toHaveCount(0)
  await page.getByRole('button', { name: 'Cross off game 1' }).click()
  await enterGame(page, 2, 'Phoenix Rising')
  await expect(page.getByRole('heading', { name: 'Series over' })).toBeVisible()
  await expect(page.getByText(/Phoenix Rising won 2 to 0/)).toBeVisible()
  await expect(board.locator('s')).toHaveCount(20)

  await page.getByRole('link', { name: 'Simulator' }).click()
  await expect(page.getByText('This series is over')).toBeVisible()
  await page.getByRole('link', { name: 'Live' }).click()
  await page.getByRole('button', { name: 'Start over' }).click()
  await page.getByRole('button', { name: 'Erase and start over' }).click()
  await expect(page.getByRole('heading', { name: 'Game 1', level: 1 })).toBeVisible()
  await expectClean(page)
})

test('reduced motion crosses off at once', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await startSeries(page)
  await page.goto('/live')
  await enterGame(page, 1, 'Dire Wolves')
  await expect(page.getByRole('heading', { name: 'Game 2', level: 1 })).toBeVisible({ timeout: 1000 })
})

test('one click fills an example series and plans it', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Try an example series' }).click()
  await expect(page.getByRole('heading', { name: 'War plan', level: 1 })).toBeVisible()
  await expect(page.getByText('Phoenix Rising vs Dire Wolves, best of 5')).toBeVisible()
  await expect(page.getByRole('region', { name: 'Game 5', exact: true }).getByText('Ban', { exact: true }).first()).toBeVisible()
  await expectClean(page)

  // Never offered over a series that is already set
  await page.getByRole('link', { name: 'Setup' }).click()
  await expect(page.getByRole('button', { name: 'Build war plan' })).toBeEnabled()
  await expect(page.getByRole('button', { name: 'Try an example series' })).toHaveCount(0)
})

test('the example series crosses off game 1 in two clicks', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Try an example series' }).click()
  await expect(page.getByText(/play as usual|plays as usual/).first()).toBeVisible()
  await expect(page.getByRole('region', { name: 'Pool health' }).getByText(/^≈\d/).first()).toBeVisible()
  await page.getByRole('link', { name: 'Live' }).click()
  await page.getByRole('button', { name: 'Fill game 1 with an example' }).click()
  await page.getByRole('button', { name: 'Cross off game 1' }).click()
  await expect(page.getByRole('region', { name: 'Burned this series' }).locator('s')).toHaveCount(10)
  await expect(page.getByRole('button', { name: /with an example/ })).toHaveCount(0)
  await expectClean(page)
})

test('credibility is reachable from the badge', async ({ page }) => {
  await page.goto('/scout/SYN-T02')
  await page.getByRole('link', { name: 'Model accuracy' }).click()
  await expect(page.getByRole('heading', { name: 'Model credibility' })).toBeVisible()
  // The demo has no accuracy of its own, so the published one is shown as what it is
  await expect(page.getByText('Measured on GRID data')).toBeVisible()
  await expect(page.getByText('These figures are not about the demo teams')).toBeVisible()
  for (const figure of ['74.8%', '59.6%', '71.2%', '54.6%', /n=8,850 picks from 355 series/, /n=2,980 picks from 108 series/]) {
    await expect(page.getByRole('region', { name: "The real pick was in Ember's top 5" }).getByText(figure)).toBeVisible()
  }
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

test('scrim ledger changes our predictions, and travels as CSV', async ({ page }, info) => {
  // Both screen sizes run at once against one ledger, so each has its own team
  const team = info.project.name === '1440x900' ? 'SYN-T03' : 'SYN-T04'
  await page.goto(`/pool/${team}`)
  const ledger = page.getByRole('region', { name: 'Scrim ledger' })
  await expect(ledger.getByText('No scrims yet')).toBeVisible()
  const row = ledger.getByRole('table', { name: 'Add a scrim' }).locator('tbody tr').first()
  const top = page.getByRole('region', { name: 'Players' }).locator('tbody').first().locator('.highlight')

  // Two clicks for a champion on the list
  await row.getByRole('button').nth(1).click()
  await row.getByRole('button', { name: 'Won' }).click()
  await expect(ledger.getByText(/^Saved: /)).toBeVisible()
  const entries = ledger.getByRole('table', { name: 'Scrim entries' }).locator('tbody tr')
  await expect(entries).toHaveCount(1)
  await ledger.getByRole('button', { name: 'Undo' }).click()
  await expect(ledger.getByText('No scrims yet')).toBeVisible()

  // A file with good rows, a bad one, and then the same file again
  const player = (await row.locator('td').first().locator('span').first().innerText()).trim()
  const day = new Date(Date.now() - 86_400_000 * 2).toISOString().slice(0, 10)
  const good = Array.from({ length: 12 }, () => `${day},${player},Teemo,W,5`).join('\n')
  const file = {
    name: 'block.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from(`date,player,champion,result,comfort\n${good}\n${day},Nobody,Teemo,W,5\n`),
  }
  await ledger.getByLabel('CSV file with scrims').setInputFiles(file)
  await expect(ledger.getByText(/no player called “Nobody”/i)).toBeVisible()
  await ledger.getByRole('button', { name: 'Import 12 scrims' }).click()
  await expect(ledger.getByText('Imported 12 scrims.')).toBeVisible()
  await expect(top).toHaveText('Teemo')
  await expect(ledger.getByText('Never shown on stage, ready in scrims')).toBeVisible()
  await expectClean(page)

  const [download] = await Promise.all([
    page.waitForEvent('download'),
    ledger.getByRole('link', { name: 'Export CSV' }).click(),
  ])
  await ledger.getByLabel('CSV file with scrims').setInputFiles(await download.path())
  await expect(ledger.getByText(/12 already in the ledger/)).toBeVisible()
  await expect(ledger.getByRole('button', { name: /^Import \d/ })).toHaveCount(0)
  await ledger.getByRole('button', { name: 'Close' }).click()

  // The plan can use it, and says the opponent does not know
  await page.addInitScript((id) => localStorage.setItem('ember.series', JSON.stringify({ teamIds: { our: id, opponent: 'SYN-T01' }, bestOf: 5 })), team)
  await page.goto('/simulator')
  await expect(page.getByText(/Counts 12 scrims from your ledger/)).toBeVisible()
  await expect(page.getByText(/Never shown on stage\./)).toBeVisible()
  await expectClean(page)

  await page.goto(`/scout/${team}`)
  await expect(page.getByRole('region', { name: 'Players' })).toBeVisible()
  await expect(page.getByText('Teemo')).toHaveCount(0)
})
