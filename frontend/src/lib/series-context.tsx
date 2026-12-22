import { type ReactNode, useCallback, useEffect, useMemo, useState } from 'react'
import { useTeams } from './queries'
import type { Side } from './scouting'
import { burnedIn, liveLocks } from './series'
import { type SeriesConfig, SeriesContext, type SeriesContextValue } from './use-series'

const STORAGE_KEY = 'ember.series'
const FRESH_SERIES = { played: [], extraBurned: [], sides: {}, draft: {}, locks: [] }
const INITIAL: SeriesConfig = { teamIds: { our: null, opponent: null }, bestOf: 5, patchChanges: [], ...FRESH_SERIES }

function restore(): SeriesConfig {
  try {
    return { ...INITIAL, ...JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}') }
  } catch {
    return INITIAL
  }
}

/** The series being prepared or played. Kept on this computer only, so it survives a closed browser. */
export function SeriesProvider({ children }: { children: ReactNode }) {
  const [config, setConfig] = useState(restore)
  const { data } = useTeams()

  useEffect(() => localStorage.setItem(STORAGE_KEY, JSON.stringify(config)), [config])

  const setTeam = useCallback(
    (side: Side, teamId: string) =>
      setConfig((c) =>
        c.teamIds[side] === teamId ? c : { ...c, ...FRESH_SERIES, example: false, teamIds: { ...c.teamIds, [side]: teamId } },
      ),
    [],
  )

  const value = useMemo<SeriesContextValue>(() => {
    const find = (id: string | null) => data?.teams.find((t) => t.team_id === id) ?? null
    return {
      config,
      burned: burnedIn(config),
      locks: liveLocks(config),
      teams: { our: find(config.teamIds.our), opponent: find(config.teamIds.opponent) },
      setTeam,
      startExample: (our, opponent, bestOf) =>
        setConfig((c) => ({ ...INITIAL, patchChanges: c.patchChanges, teamIds: { our, opponent }, bestOf, example: true })),
      setBestOf: (bestOf) => setConfig((c) => ({ ...c, bestOf })),
      setWindow: ({ dateFrom, dateTo }) => setConfig((c) => ({ ...c, dateFrom, dateTo })),
      setExtraBurned: (extraBurned) => setConfig((c) => ({ ...c, extraBurned })),
      setPlayed: (played) => setConfig((c) => ({ ...c, played })),
      setDraft: (draft) => setConfig((c) => ({ ...c, draft })),
      setLocks: (locks) => setConfig((c) => ({ ...c, locks })),
      setSide: (game, side) => setConfig((c) => ({ ...c, sides: { ...c.sides, [game]: side } })),
      setPatchChanges: (patch, changes) =>
        setConfig((c) => ({ ...c, patchChanges: changes.map((change) => ({ ...change, patch })) })),
      clearSeries: () => setConfig((c) => ({ ...c, ...FRESH_SERIES })),
    }
  }, [config, data, setTeam])

  return <SeriesContext value={value}>{children}</SeriesContext>
}
