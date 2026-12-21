// Regenerates docs/screenshots/ from a running app: node e2e/screenshots.mjs [baseUrl] [ourTeam] [opponent]
import { chromium } from '@playwright/test'
import { mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const [base = 'http://localhost:5173', our = 'Cloud9 Kia', opponent = 'Team Liquid Alienware'] = process.argv.slice(2)
const out = fileURLToPath(new URL('../../docs/screenshots/', import.meta.url))
await mkdir(out, { recursive: true })

const { teams } = await (await fetch(`${base}/api/teams`)).json()
const id = (name) => teams.find((t) => t.name === name).team_id
const series = { teamIds: { our: id(our), opponent: id(opponent) }, bestOf: 5 }
const latest = async (team) =>
  (await (await fetch(`${base}/api/teams/${team}/predictions`)).json()).players.map((p) => p.predictions[0].champion)
const lineup = async (team) =>
  (await (await fetch(`${base}/api/teams/${team}/predictions`)).json()).players.filter((p) => p.in_lineup)
/** A likely first game: everyone on their top pick nobody else took */
const firstGame = []
for (const team of ['our', 'opponent']) {
  for (const p of await lineup(series.teamIds[team])) {
    const free = p.predictions.find((c) => !firstGame.some((o) => o.champion === c.champion))
    firstGame.push({ champion: free.champion, team, player_id: p.player_id, player_name: p.player_name })
  }
}
const played = [{ game: 1, ourSide: 'blue', winner: 'our', picks: firstGame }]
const burned = (await latest(series.teamIds.opponent)).slice(0, 3)

const shots = [
  { name: 'series-setup', path: '/' },
  { name: 'scouting-report', path: `/scout/${series.teamIds.opponent}` },
  { name: 'scouting-report-burned', path: `/scout/${series.teamIds.opponent}`, burned },
  { name: 'scouting-draft-habits', path: `/scout/${series.teamIds.opponent}`, scroll: true },
  { name: 'our-pool', path: `/pool/${series.teamIds.our}` },
  { name: 'simulator', path: '/simulator' },
  { name: 'simulator-what-if', path: '/simulator', series: { played }, click: 'What if' },
  { name: 'simulator-pool-health', path: '/simulator', scroll: true },
  { name: 'live', path: '/live', series: { played } },
  { name: 'credibility', path: '/credibility' },
  { name: 'about', path: '/about' },
]

const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL ?? 'msedge' })
const capture = async ([width, height], shot) => {
  const context = await browser.newContext({ viewport: { width, height } })
  await context.addInitScript(
    (state) => localStorage.setItem('ember.series', state),
    JSON.stringify({ ...series, extraBurned: shot.burned ?? [], ...shot.series }),
  )
  const page = await context.newPage()
  page.on('console', (m) => m.type() === 'error' && console.log(`${shot.name} ${width}: ${m.text()}`))
  await page.goto(base + shot.path, { waitUntil: 'networkidle' })
  if (shot.click) await page.getByRole('button', { name: shot.click }).click()
  if (shot.scroll) await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight))
  await page.waitForTimeout(500)
  await page.screenshot({ path: `${out}${shot.name}-${width}x${height}.png` })
  await context.close()
}
for (const size of [[1440, 900], [1280, 800]]) await Promise.all(shots.map((s) => capture(size, s)))
await browser.close()
console.log(`${shots.length * 2} screenshots in ${out}`)
