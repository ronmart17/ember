import { describe, expect, it } from 'vitest'
import { asUsual, biggestGain, planCost, tightestPool } from './plan'
import type { GamePlan, PlanItem, PlayerPoolHealth } from './types'

const player = (player_name: string, comfort_total: number, ...left: number[]): PlayerPoolHealth => ({
  player_id: player_name,
  player_name,
  role: 'bot',
  team: 'our',
  comfort_total,
  comfort_from_scrims: 0,
  games: left.map((comfort_left, i) => ({ game: 5 - left.length + i + 1, comfort_left, pool_left: 1, at_least_3: 1 })),
})
const note = (...pool_health: PlayerPoolHealth[]) => tightestPool({ pool_health }, 'our')?.note

describe('tightest pool', () => {
  it('names who has least left at the end, not who starts with least', () => {
    expect(note(player('Deep', 15, 15, 7.6), player('Tight', 5, 5, 1.9))).toBe(
      'Tight runs out first: 2 comfort picks left by game 5',
    )
    expect(note(player('A', 4, 4, 3), player('B', 6, 6, 1.2))).toBe('B runs out first: 1 comfort pick left by game 5')
  })

  it('says when it is close', () => {
    expect(note(player('A', 12, 12, 5.4), player('B', 12, 12, 5.6))).toMatch(/^A runs out first: 5 .*, B close behind$/)
  })

  it('handles empty pools, the last game and no data', () => {
    expect(note(player('New', 0, 0, 0), player('A', 5, 5, 2))).toBe('New has no comfort picks to begin with')
    expect(note(player('A', 5, 0.3), player('B', 9, 6))).toBe('A has the fewest options: no comfort picks left for game 5')
    expect(tightestPool({ pool_health: [player('A', 5, 5)] }, 'opponent')).toBeNull()
  })
})

describe('biggest gain', () => {
  const game = (n: number, with_plan: number, without_plan: number) => ({ game: n, with_plan, without_plan })
  it('finds the game the plan helps most', () => {
    expect(biggestGain({ comfort_by_game: [game(4, 0.7, 0.68), game(5, 0.65, 0.6)] })?.game).toBe(5)
  })
  it('stays quiet without a real gain or a choice of games', () => {
    expect(biggestGain({ comfort_by_game: [game(4, 0.7, 0.7), game(5, 0.6, 0.62)] })).toBeNull()
    expect(biggestGain({ comfort_by_game: [game(5, 0.9, 0.5)] })).toBeNull()
  })
})

describe('plan cost', () => {
  const item = (type: PlanItem['type'], champion: string): PlanItem => ({
    type, champion, player_id: 'p', player_name: 'P', reason: '', detail: '', scrim: null,
  })
  const games: GamePlan[] = [
    { game: 3, our_side: 'blue', items: [item('burn', 'Bard')] },
    { game: 4, our_side: 'red', items: [item('save', 'Yunara'), item('burn', 'Gnar'), item('ban', 'Ahri')] },
    { game: 5, our_side: 'blue', items: [item('save', 'Orianna'), item('save', 'Karma')] },
  ]
  const at = (game: number, without_plan: number, with_plan: number) =>
    planCost({ games, comfort_by_game: [{ game, without_plan, with_plan }] }, game)

  it('says what is given up and for what', () => {
    expect(at(3, 0.711, 0.678)).toBe('Costs comfort here, 71% to 68%: Yunara, Orianna, and Karma wait for later')
    expect(at(5, 0.62, 0.6)).toBe('Costs comfort here, 62% to 60%')
  })
  it('stays quiet when the plan does not cost a point', () => {
    expect(at(3, 0.678, 0.711)).toBeNull()
    expect(at(3, 0.681, 0.678)).toBeNull()
  })
})

describe('players the plan leaves alone', () => {
  const players = (['top', 'jungle', 'mid'] as const).map((role) => ({ player_id: role, role, team: 'our' as const }))

  it('lists their roles, not counting bans', () => {
    const items = [{ type: 'burn' as const, player_id: 'top' }, { type: 'ban' as const, player_id: 'jungle' }]
    expect(asUsual(items, players, [])).toBe('Our jungle and mid play as usual')
  })

  it('leaves out a what-if pick, and says nothing without a plan', () => {
    const lock = { game: 1, team: 'our' as const, action: 'pick' as const, champion: 'Vi', player_id: 'jungle' }
    expect(asUsual([{ type: 'save', player_id: 'top' }], players, [lock])).toBe('Our mid plays as usual')
    expect(asUsual([], players, [])).toBeNull()
  })
})
