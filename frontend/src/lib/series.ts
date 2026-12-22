import type { LockedAction, MapSide, PatchChange, SimulateRequest, TeamKey } from './types'

export interface PlayedPick {
  champion: string
  team: TeamKey
  player_id: string
  player_name: string
}

export interface PlayedGame {
  game: number
  ourSide: MapSide
  winner: TeamKey
  picks: PlayedPick[]
}

export interface SeriesState {
  teamIds: Record<TeamKey, string | null>
  bestOf: 3 | 5
  /** Games finished in Live, in order */
  played: PlayedGame[]
  /** Champions crossed off by hand, outside Live */
  extraBurned: string[]
  /** Only the games whose side was changed; see sideOf */
  sides: Record<number, MapSide>
  /** The game being entered in Live: champion by player id */
  draft: Record<string, string>
  /** Opened with "Try an example series", so Live offers to fill game 1 */
  example?: boolean
  /** What-if picks and bans */
  locks: LockedAction[]
  /** Coach input, tied to the patch it was written for */
  patchChanges: (PatchChange & { patch: string })[]
}

export const burnedIn = (s: Pick<SeriesState, 'played' | 'extraBurned'>) => [
  ...new Set([...s.played.flatMap((g) => g.picks.map((p) => p.champion)), ...s.extraBurned]),
]

export const nextGame = (s: Pick<SeriesState, 'played'>) => s.played.length + 1

export const score = (s: Pick<SeriesState, 'played'>): Record<TeamKey, number> => ({
  our: s.played.filter((g) => g.winner === 'our').length,
  opponent: s.played.filter((g) => g.winner === 'opponent').length,
})

export function isOver(s: Pick<SeriesState, 'played' | 'bestOf'>) {
  const { our, opponent } = score(s)
  return Math.max(our, opponent) > s.bestOf / 2 || s.played.length >= s.bestOf
}

/** Sides alternate from game to game, starting on blue, unless the coach says otherwise. */
export const sideOf = (s: Pick<SeriesState, 'sides'>, game: number): MapSide =>
  s.sides[game] ?? (game % 2 ? 'blue' : 'red')

/** Locks that still make sense: the game is not played yet and the champion is not burned. */
export function liveLocks(s: Pick<SeriesState, 'locks' | 'played' | 'extraBurned' | 'bestOf'>) {
  const burned = new Set(burnedIn(s))
  return s.locks.filter((l) => l.game >= nextGame(s) && l.game <= s.bestOf && !burned.has(l.champion))
}

export function simulateRequest(s: SeriesState, patch: string | undefined): SimulateRequest | null {
  const { our, opponent } = s.teamIds
  if (!our || !opponent || patch === undefined || isOver(s)) return null
  const games = Array.from({ length: s.bestOf }, (_, i) => i + 1).filter((g) => g >= nextGame(s))
  return {
    our_team_id: our,
    opponent_team_id: opponent,
    best_of: s.bestOf,
    next_game: nextGame(s),
    our_sides: Object.fromEntries(games.map((g) => [g, sideOf(s, g)])),
    burned: burnedIn(s),
    locks: liveLocks(s),
    patch_changes: s.patchChanges
      .filter((c) => c.patch === patch)
      .map(({ champion, direction, strength }) => ({ champion, direction, strength })),
  }
}

/** A likely game: everyone, in order, on their likeliest champion nobody else has. */
export function exampleDraft(players: { player_id: string; predictions: { champion: string }[] }[], burned: string[]) {
  const taken = new Set(burned)
  const draft: Record<string, string> = {}
  for (const { player_id, predictions } of players) {
    const free = predictions.find((p) => !taken.has(p.champion))
    if (!free) continue
    taken.add(free.champion)
    draft[player_id] = free.champion
  }
  return draft
}

export const SIDE_LABEL: Record<MapSide, string> = { blue: 'Blue side', red: 'Red side' }
