import { describe, expect, it } from 'vitest'
import { burnedIn, exampleDraft, isOver, liveLocks, nextGame, type PlayedGame, score, type SeriesState, sideOf, simulateRequest } from './series'

const game = (n: number, winner: 'our' | 'opponent', ...champions: string[]): PlayedGame => ({
  game: n,
  ourSide: 'blue',
  winner,
  picks: champions.map((champion) => ({ champion, team: 'our', player_id: 'p', player_name: 'P' })),
})

const state: SeriesState = {
  teamIds: { our: 'a', opponent: 'b' },
  bestOf: 5,
  played: [game(1, 'our', 'Ahri', 'Vi')],
  extraBurned: ['Vi', 'Jinx'],
  sides: { 3: 'red' },
  draft: {},
  locks: [
    { game: 1, team: 'our', action: 'pick', champion: 'Gnar', player_id: 'p' },
    { game: 2, team: 'our', action: 'ban', champion: 'Ahri' },
    { game: 3, team: 'our', action: 'ban', champion: 'Rumble' },
  ],
  patchChanges: [
    { champion: 'Gnar', direction: 'buff', strength: 'light', patch: '16.17' },
    { champion: 'Vi', direction: 'nerf', strength: 'strong', patch: '16.16' },
  ],
}

describe('series state', () => {
  it('burns each champion once', () => {
    expect(burnedIn(state)).toEqual(['Ahri', 'Vi', 'Jinx'])
  })

  it('ends when a team has won most of the games', () => {
    expect(isOver(state)).toBe(false)
    const swept = { ...state, played: [1, 2, 3].map((n) => game(n, 'our')) }
    expect(score(swept)).toEqual({ our: 3, opponent: 0 })
    expect(isOver(swept)).toBe(true)
    expect(isOver({ ...swept, played: [game(1, 'our'), game(2, 'opponent'), game(3, 'our'), game(4, 'opponent')] })).toBe(false)
    expect(isOver({ ...state, bestOf: 3, played: [game(1, 'our'), game(2, 'our')] })).toBe(true)
  })

  it('alternates sides unless told otherwise', () => {
    expect([1, 2, 3, 4].map((g) => sideOf(state, g))).toEqual(['blue', 'red', 'red', 'red'])
  })

  it('drops locks that can no longer happen', () => {
    expect(liveLocks(state).map((l) => l.champion)).toEqual(['Rumble'])
  })

  it('asks only for what is left, on this patch', () => {
    const request = simulateRequest(state, '16.17')!
    expect(nextGame(state)).toBe(2)
    expect(request.next_game).toBe(2)
    expect(Object.keys(request.our_sides)).toEqual(['2', '3', '4', '5'])
    expect(request.patch_changes).toEqual([{ champion: 'Gnar', direction: 'buff', strength: 'light' }])
    expect(simulateRequest({ ...state, teamIds: { our: 'a', opponent: null } }, '16.17')).toBeNull()
  })
})

describe('example game', () => {
  const player = (player_id: string, ...champions: string[]) => ({
    player_id,
    predictions: champions.map((champion) => ({ champion })),
  })

  it('gives everyone their likeliest champion that is still free', () => {
    const players = [player('a', 'Vi', 'Ahri'), player('b', 'Ahri', 'Gnar'), player('c', 'Vi')]
    expect(exampleDraft(players, ['Vi'])).toEqual({ a: 'Ahri', b: 'Gnar' })
  })
})
