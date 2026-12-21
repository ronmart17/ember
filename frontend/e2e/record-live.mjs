// Records docs/media/live-cross-off.gif from a running app: node e2e/record-live.mjs [baseUrl] [ourTeam] [opponent]
import { chromium } from '@playwright/test'
import gifenc from 'gifenc'
import { mkdir, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { PNG } from 'pngjs'

const { GIFEncoder, applyPalette, quantize } = gifenc
const [base = 'http://localhost:5173', our = 'Cloud9 Kia', opponent = 'Team Liquid Alienware'] = process.argv.slice(2)
const out = fileURLToPath(new URL('../../docs/media/', import.meta.url))
const [width, height] = [1280, 800]
const LAST_FRAME_MS = 3000

const { teams } = await (await fetch(`${base}/api/teams`)).json()
const id = (name) => teams.find((t) => t.name === name).team_id
const series = { teamIds: { our: id(our), opponent: id(opponent) }, bestOf: 5 }

const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL ?? 'msedge' })
const page = await (await browser.newContext({ viewport: { width, height } })).newPage()
await page.addInitScript((s) => localStorage.setItem('ember.series', s), JSON.stringify(series))
await page.goto(`${base}/live`)
await page.getByRole('region', { name: 'Plan for game 1' }).getByRole('listitem').first().waitFor()

// Everyone on their likeliest champion
const lineups = page.getByRole('table').filter({ hasText: 'Pool left' })
for (const team of [0, 1]) {
  for (const row of await lineups.nth(team).locator('tbody tr').all()) await row.getByRole('button').first().click()
}
await page.getByRole('group', { name: 'Winner' }).getByRole('button', { name: our }).click()
await page.waitForLoadState('networkidle')
await page.mouse.move(0, 0)
await page.waitForTimeout(400)

// The browser sends a frame whenever something on the page changes
const shots = []
const cdp = await page.context().newCDPSession(page)
cdp.on('Page.screencastFrame', ({ data, metadata, sessionId }) => {
  shots.push({ data, at: metadata.timestamp * 1000 })
  void cdp.send('Page.screencastFrameAck', { sessionId })
})
await cdp.send('Page.startScreencast', { format: 'png' })
await page.waitForTimeout(900)
await page.getByRole('button', { name: 'Cross off game 1' }).click()
await page.getByRole('region', { name: 'Plan for game 2' }).getByRole('listitem').first().waitFor()
await page.waitForTimeout(800)
await cdp.send('Page.stopScreencast')
await browser.close()

// About 15 frames a second is enough for the stroke and keeps the file small
const frames = shots.filter((s, i) => i === 0 || i === shots.length - 1 || Math.floor(s.at / 66) !== Math.floor(shots[i - 1].at / 66))
const images = frames.map((f) => PNG.sync.read(Buffer.from(f.data, 'base64')).data)
// One palette for the whole clip, from its start, middle and end; the last slot means "same as before"
const sample = Buffer.concat([images[0], images[Math.floor(images.length / 2)], images.at(-1)])
const palette = quantize(sample, 255)
const SAME = palette.length
const gif = GIFEncoder()
let before
images.forEach((rgba, i) => {
  const index = applyPalette(rgba, palette)
  const pixels = before ? index.map((v, p) => (v === before[p] ? SAME : v)) : index
  gif.writeFrame(pixels, width, height, {
    palette: i === 0 ? [...palette, [0, 0, 0]] : undefined,
    transparent: i > 0,
    transparentIndex: SAME,
    dispose: 1,
    delay: i === frames.length - 1 ? LAST_FRAME_MS : Math.max(20, frames[i + 1].at - frames[i].at),
  })
  before = index
})
gif.finish()
await mkdir(out, { recursive: true })
await writeFile(`${out}live-cross-off.gif`, gif.bytes())
console.log(`${frames.length} frames, ${Math.round(gif.bytes().length / 1024)} KB, ${((frames.at(-1).at - frames[0].at) / 1000).toFixed(1)} s`)
