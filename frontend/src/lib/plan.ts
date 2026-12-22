import type { LockedAction, PlanItem, PlayerPoolHealth, SimulateResponse, TeamKey } from './types'

/** Two players this close (in comfort champions) cannot be told apart as the tightest */
const CLOSE = 0.5

/** Who has the fewest comfort champions left when the last game starts, as a margin note. */
export function tightestPool(plan: Pick<SimulateResponse, 'pool_health'>, team: TeamKey) {
  const ranked = plan.pool_health
    .filter((p) => p.team === team && p.games.length > 0)
    .map((player) => ({ player, end: player.games.at(-1)! }))
    .sort((a, b) => a.end.comfort_left - b.end.comfort_left)
  if (ranked.length === 0) return null

  const [first, second] = ranked
  const name = first.player.player_name
  if (first.player.comfort_total === 0) return { ...first, note: `${name} has no comfort picks to begin with` }

  const left = Math.round(first.end.comfort_left)
  const picks = `${left || 'no'} comfort ${left === 1 ? 'pick' : 'picks'} left`
  // With one game to go nobody runs out any more
  const claim =
    first.player.games.length > 1
      ? `${name} runs out first: ${picks} by game ${first.end.game}`
      : `${name} has the fewest options: ${picks} for game ${first.end.game}`
  const tied = second && second.end.comfort_left - first.end.comfort_left < CLOSE
  return { ...first, note: tied ? `${claim}, ${second.player.player_name} close behind` : claim }
}

/** The game where the plan adds most comfort picks. Null with one game left, or if it never adds a point. */
export function biggestGain({ comfort_by_game: games }: Pick<SimulateResponse, 'comfort_by_game'>) {
  if (games.length < 2) return null
  const gain = (g: (typeof games)[number]) => g.with_plan - g.without_plan
  const best = games.reduce((a, b) => (gain(b) > gain(a) ? b : a))
  return gain(best) >= 0.01 ? best : null
}

const points = (share: number) => Math.round(share * 100)
const list = new Intl.ListFormat('en-US')

/** What the plan gives up in one game, and what for. Null when it costs nothing there. */
export function planCost(
  { comfort_by_game, games }: Pick<SimulateResponse, 'comfort_by_game' | 'games'>,
  game: number,
): string | null {
  const at = comfort_by_game.find((g) => g.game === game)
  if (!at || points(at.with_plan) >= points(at.without_plan)) return null
  const cost = `Costs comfort here, ${points(at.without_plan)}% to ${points(at.with_plan)}%`
  const saved = games.filter((g) => g.game > game).flatMap((g) => g.items.filter((i) => i.type === 'save'))
  if (saved.length === 0) return cost
  return `${cost}: ${list.format(saved.map((i) => i.champion))} ${saved.length === 1 ? 'waits' : 'wait'} for later`
}

/** Our players with no burn, save or what-if pick in a game, by role. Null when there are none, or no plan. */
export function asUsual(
  items: Pick<PlanItem, 'type' | 'player_id'>[],
  players: Pick<PlayerPoolHealth, 'player_id' | 'role' | 'team'>[],
  locks: LockedAction[],
): string | null {
  if (items.length === 0) return null
  const named = new Set([
    ...items.filter((i) => i.type !== 'ban').map((i) => i.player_id),
    ...locks.filter((l) => l.team === 'our' && l.action === 'pick').map((l) => l.player_id),
  ])
  const roles = players.filter((p) => p.team === 'our' && !named.has(p.player_id)).map((p) => p.role)
  if (roles.length === 0) return null
  return `Our ${list.format(roles)} ${roles.length === 1 ? 'plays' : 'play'} as usual`
}
