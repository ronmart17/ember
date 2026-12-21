// Regenerates docs/screenshots/ from a running app: node e2e/screenshots.mjs [baseUrl] [ourTeam] [opponent]
// In demo mode it takes the scrim shots instead, with invented scrims that it removes afterwards.
// Real scrims are private: with any in the ledger, nothing is captured.
import { chromium } from '@playwright/test'
import { mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const args = process.argv.slice(2)
const base = args[0] ?? 'http://localhost:5173'
const demo = (await (await fetch(`${base}/api/meta/info`)).json()).source === 'synthetic'
const our = args[1] ?? (demo ? 'Phoenix Rising' : 'Cloud9 Kia')
const opponent = args[2] ?? (demo ? 'Dire Wolves' : 'Team Liquid Alienware')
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

const scrims = `${base}/api/teams/${series.teamIds.our}/scrims`
if ((await (await fetch(scrims)).json()).entries.length) throw new Error('The ledger is not empty. Point EMBER_SCRIM_DB at a new file.')
let invented = []
if (demo) {
  const five = await lineup(series.teamIds.our)
  const by = (role) => five.find((p) => p.role === role)
  const day = (ago) => new Date(Date.now() - ago * 86_400_000).toISOString().slice(0, 10)
  const block = (player, champion, results, comfort) =>
    [...results].map((r, i) => ({ player_id: by(player).player_id, champion, played_on: day(2 + i * 3), won: r === 'W', comfort }))
  const entries = [
    ...block('top', 'Teemo', 'WWLW', 4),
    ...block('top', by('top').predictions[1].champion, 'WL', 3),
    ...block('mid', 'Vex', 'WWWLWW', 5),
    ...block('mid', by('mid').predictions[0].champion, 'LLW', 2),
    ...block('bot', 'Nilah', 'WLW', 4),
    ...block('support', by('support').predictions[2].champion, 'WW', 4),
  ]
  const res = await fetch(scrims, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(entries) })
  invented = (await res.json()).ids
}

const shots = demo ? [
  { name: 'our-pool-with-scrims', path: `/pool/${series.teamIds.our}` },
  { name: 'scrim-ledger', path: `/pool/${series.teamIds.our}`, click: 'Add scrims' },
  { name: 'simulator-with-scrims', path: '/simulator' },
] : [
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
if (invented.length) await fetch(`${scrims}?${new URLSearchParams(invented.map((i) => ['ids', i]))}`, { method: 'DELETE' })
console.log(`${shots.length * 2} screenshots in ${out}`)
