import type { ChampionStat, DraftTendencies } from './types'

export type Side = 'our' | 'opponent'

export const COMFORT_GAMES = 3
/** Below this many games a figure is drawn as a low sample */
export const LOW_SAMPLE = 10
const SIGNATURE_GAMES = 5
const SIGNATURE_WIN_RATE = 0.55

export const isSignature = (c: ChampionStat) => c.games >= SIGNATURE_GAMES && c.win_rate >= SIGNATURE_WIN_RATE

export interface SpendPoint {
  game: number
  /** Share of this game number's picks that come from the team's favourites */
  share: number
  games: number
  topPicks: { champion: string; count: number }[]
}

export const FAVOURITES = 10
const PICKS_PER_GAME = 5

/** How much a team still leans on its ten most-picked champions as the series goes on. */
export function spendCurve(byGame: DraftTendencies['pick_order_by_game_number']): SpendPoint[] {
  const totals = new Map<string, number>()
  for (const picks of Object.values(byGame)) {
    for (const p of picks) totals.set(p.champion, (totals.get(p.champion) ?? 0) + p.count)
  }
  const favourites = new Set(
    [...totals].sort((a, b) => b[1] - a[1]).slice(0, FAVOURITES).map(([champion]) => champion),
  )
  return Object.entries(byGame)
    .map(([game, picks]) => {
      const total = picks.reduce((sum, p) => sum + p.count, 0)
      const spent = picks.reduce((sum, p) => sum + (favourites.has(p.champion) ? p.count : 0), 0)
      return {
        game: Number(game),
        share: total ? spent / total : 0,
        games: Math.round(total / PICKS_PER_GAME),
        topPicks: picks.slice(0, 5),
      }
    })
    .sort((a, b) => a.game - b.game)
}

interface NoteInput {
  top: string | undefined
  stat: ChampionStat | undefined
  playedLastSeries: boolean
  lowSample: boolean
  /** The player's most-played champion, when it is already burned */
  burnedFavourite: string | undefined
}

/** The margin note next to a player: why the top prediction is what it is. No numbers. */
export function whyNote({ top, stat, playedLastSeries, lowSample, burnedFavourite }: NoteInput): string | null {
  if (!top) return null
  if (lowSample) return 'Few games on record, so this leans on what others in the role play'
  if (burnedFavourite) return `${burnedFavourite} is gone, watch for ${top}`
  if (!stat || stat.games < COMFORT_GAMES) return `${top} is popular in the role, but rare for this player`
  if (isSignature(stat)) return playedLastSeries ? `${top} works, and came out last series too` : `${top} is a proven pick`
  return playedLastSeries ? `${top} is a regular, and came out last series` : `${top} is a regular pick`
}
