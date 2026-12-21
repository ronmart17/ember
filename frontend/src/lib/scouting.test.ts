import { describe, expect, it } from 'vitest'
import { formatDate, initials, isoToUs, percent, usToIso } from './format'
import { championIconUrl } from './queries'
import { isSignature, spendCurve, whyNote } from './scouting'

describe('championIconUrl', () => {
  const catalog = {
    version: '16.24.1',
    champions: [
      { name: 'Wukong', ddragon_key: 'MonkeyKing', tags: [] },
      { name: 'New Champ', ddragon_key: null, tags: [] },
    ],
  }

  it('uses the key from the API, not the display name', () => {
    expect(championIconUrl(catalog, 'Wukong')).toContain('/16.24.1/img/champion/MonkeyKing.png')
  })

  it('returns null instead of guessing', () => {
    expect(championIconUrl(catalog, 'New Champ')).toBeNull()
    expect(championIconUrl(catalog, 'Missing')).toBeNull()
    expect(championIconUrl({ ...catalog, version: '' }, 'Wukong')).toBeNull()
  })
})

describe('spendCurve', () => {
  it('measures the share of favourites per game number', () => {
    const favourites = Array.from({ length: 10 }, (_, i) => ({ champion: `F${i}`, count: 2 }))
    const curve = spendCurve({
      '2': [{ champion: 'F0', count: 1 }, { champion: 'X', count: 1 }, { champion: 'Y', count: 1 }, { champion: 'Z', count: 2 }],
      '1': favourites,
    })
    expect(curve.map((p) => p.game)).toEqual([1, 2])
    expect(curve[0]).toMatchObject({ share: 1, games: 4 })
    expect(curve[1].games).toBe(1)
    expect(curve[1].share).toBeLessThan(1)
  })
})

it('needs both volume and results for a signature pick', () => {
  const stat = { champion: 'Vi', champion_id: '', wins: 0, last_played: '' }
  expect(isSignature({ ...stat, games: 5, win_rate: 0.55 })).toBe(true)
  expect(isSignature({ ...stat, games: 4, win_rate: 1 })).toBe(false)
  expect(isSignature({ ...stat, games: 20, win_rate: 0.5 })).toBe(false)
})

it('formats', () => {
  expect(percent(0.5008, 1)).toBe('50.1%')
  expect(initials('Cloud9 Kia')).toBe('CK')
  expect(initials('Fnatic')).toBe('FN')
})

it('reads and writes US dates', () => {
  expect(formatDate('2026-10-03T23:06:48.560Z')).toBe('Oct 3, 2026')
  expect(isoToUs('2026-10-03')).toBe('10/03/2026')
  expect(usToIso('10/3/2026')).toBe('2026-10-03')
  expect(usToIso('02/30/2026')).toBeNull()
  expect(usToIso('13/01/2026')).toBeNull()
  expect(usToIso('10/03')).toBeNull()
})

it('explains the top prediction, sample size first', () => {
  const stat = { champion: 'Vi', champion_id: '', games: 8, wins: 6, win_rate: 0.75, last_played: '' }
  const base = { top: 'Vi', stat, playedLastSeries: false, lowSample: false, burnedFavourite: undefined }
  expect(whyNote(base)).toBe('Vi is a proven pick')
  expect(whyNote({ ...base, lowSample: true })).toContain('Few games on record')
  expect(whyNote({ ...base, burnedFavourite: 'Skarner' })).toBe('Skarner is gone, watch for Vi')
  expect(whyNote({ ...base, stat: undefined })).toContain('rare for this player')
  expect(whyNote({ ...base, top: undefined })).toBeNull()
})
