import AxeBuilder from '@axe-core/playwright'
import { expect, type Page, test } from '@playwright/test'

const SERIES = { teamIds: { our: 'SYN-T01', opponent: 'SYN-T02' }, bestOf: 5 }
const SCREENS = [
  { path: '/', ready: 'What moved on patch' },
  { path: '/scout/SYN-T02', ready: 'These 5 cover' },
  { path: '/pool/SYN-T01', ready: 'A scrim counts as' },
  { path: '/simulator', ready: 'runs out first' },
  { path: '/live', ready: 'Pool left' },
  { path: '/credibility', ready: 'Limitations' },
  { path: '/about', ready: 'Legal notice' },
]

test.beforeEach(({ page }) => page.addInitScript((s) => localStorage.setItem('ember.series', s), JSON.stringify(SERIES)))

async function expectAccessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice']).analyze()
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(' | ')}`)).toEqual([])
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0)
}

for (const { path, ready } of SCREENS) {
  test(`${path} is accessible, and shows where the keyboard is`, async ({ page }) => {
    await page.goto(path)
    await expect(page.getByText(ready).first()).toBeVisible()
    await expectAccessible(page)

    const unmarked = new Set<string>()
    for (let i = 0; i < 40; i++) {
      await page.keyboard.press('Tab')
      const missing = await page.evaluate(() => {
        const el = document.activeElement
        if (!el || el === document.body) return null
        const { outlineStyle, outlineWidth } = getComputedStyle(el)
        const box = el.getBoundingClientRect()
        const seen = outlineStyle !== 'none' && parseFloat(outlineWidth) > 0 && box.width > 0 && box.bottom > 0 && box.top < innerHeight
        return seen ? null : el.outerHTML.slice(0, 120)
      })
      if (missing) unmarked.add(missing)
    }
    expect([...unmarked]).toEqual([])
  })

  if (path === '/about') continue

  test(`${path} while loading and when the API fails`, async ({ page }) => {
    let release = () => {}
    const held = new Promise<void>((resolve) => (release = resolve))
    await page.route('**/api/**', async (route) => {
      await held
      await route.fulfill({ status: 500, body: '' })
    })
    await page.goto(path)
    await expect(page.getByRole('status', { name: 'Loading' }).first()).toBeVisible()
    await expectAccessible(page)
    await page.screenshot({ path: `test-results/states/loading${path.replaceAll('/', '-')}-${test.info().project.name}.png` })
    release()
    await expect(page.getByRole('button', { name: 'Try again' }).first()).toBeVisible({ timeout: 15_000 })
    await expectAccessible(page)
    await page.screenshot({ path: `test-results/states/error${path.replaceAll('/', '-')}-${test.info().project.name}.png` })
  })
}

test('one part failing never leaves a screen loading for ever', async ({ page }) => {
  await page.route('**/api/**', (route) =>
    new URL(route.request().url()).pathname === '/api/teams' ? route.continue() : route.fulfill({ status: 500, body: '' }),
  )
  for (const { path } of SCREENS.slice(0, -1)) {
    await page.goto(path)
    await expect(page.getByRole('button', { name: 'Try again' }).first()).toBeVisible()
    await expect(page.getByRole('status', { name: 'Loading' })).toHaveCount(0, { timeout: 8000 })
    await expectAccessible(page)
  }
})

test('the war plan prints on landscape paper with whole names', async ({ page }) => {
  await page.goto('/simulator')
  await expect(page.getByText('runs out first').first()).toBeVisible()
  await page.setViewportSize({ width: 971, height: 733 }) // Letter landscape between margins
  await page.emulateMedia({ media: 'print' })
  const cut = await page.getByRole('region', { name: /^Game \d$/ }).evaluateAll((sheets) =>
    sheets.flatMap((s) => [...s.querySelectorAll('.truncate')]).filter((e) => e.scrollWidth > e.clientWidth).map((e) => e.textContent),
  )
  expect(cut).toEqual([])
  await page.emulateMedia({ media: null })
  await page.pdf({ path: 'test-results/war-plan.pdf', preferCSSPageSize: true, printBackground: true })
})

test('nothing chosen yet', async ({ page }) => {
  await page.addInitScript(() => localStorage.removeItem('ember.series'))
  for (const path of ['/scout', '/pool', '/simulator', '/live']) {
    await page.goto(path)
    await expect(page.getByRole('main').getByRole('heading').first()).toBeVisible()
    await expectAccessible(page)
    await page.screenshot({ path: `test-results/states/empty${path.replaceAll('/', '-')}-${test.info().project.name}.png` })
  }
})
