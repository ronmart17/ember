import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { DateWindow } from './api'
import { useTeams } from './queries'
import type { Side } from './scouting'
import type { TeamSummary } from './types'

interface SeriesConfig extends DateWindow {
  teamIds: Record<Side, string | null>
  bestOf: 3 | 5
  /** Champions already played in this series, by either team */
  burned: string[]
}

interface SeriesContextValue {
  config: SeriesConfig
  /** Resolved against the loaded dataset; null if unset or not in it */
  teams: Record<Side, TeamSummary | null>
  setTeam: (side: Side, teamId: string) => void
  setBestOf: (bestOf: 3 | 5) => void
  setWindow: (window: DateWindow) => void
  setBurned: (burned: string[]) => void
}

const STORAGE_KEY = 'ember.series'
const INITIAL: SeriesConfig = { teamIds: { our: null, opponent: null }, bestOf: 5, burned: [] }

function restore(): SeriesConfig {
  try {
    return { ...INITIAL, ...JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? '{}') }
  } catch {
    return INITIAL
  }
}

const SeriesContext = createContext<SeriesContextValue | null>(null)

export function SeriesProvider({ children }: { children: ReactNode }) {
  const [config, setConfig] = useState(restore)
  const { data } = useTeams()

  useEffect(() => sessionStorage.setItem(STORAGE_KEY, JSON.stringify(config)), [config])

  const setTeam = useCallback(
    (side: Side, teamId: string) =>
      setConfig((c) =>
        c.teamIds[side] === teamId ? c : { ...c, teamIds: { ...c.teamIds, [side]: teamId }, burned: [] },
      ),
    [],
  )

  const value = useMemo<SeriesContextValue>(() => {
    const find = (id: string | null) => data?.teams.find((t) => t.team_id === id) ?? null
    return {
      config,
      teams: { our: find(config.teamIds.our), opponent: find(config.teamIds.opponent) },
      setTeam,
      setBestOf: (bestOf) => setConfig((c) => ({ ...c, bestOf })),
      setWindow: ({ dateFrom, dateTo }) => setConfig((c) => ({ ...c, dateFrom, dateTo })),
      setBurned: (burned) => setConfig((c) => ({ ...c, burned })),
    }
  }, [config, data, setTeam])

  return <SeriesContext value={value}>{children}</SeriesContext>
}

export function useSeries() {
  const ctx = useContext(SeriesContext)
  if (!ctx) throw new Error('useSeries must be used within SeriesProvider')
  return ctx
}
