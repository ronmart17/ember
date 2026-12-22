import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { DateWindow } from './api'
import { useDataInfo, useSimulation, useTeams } from './queries'
import type { Side } from './scouting'
import { burnedIn, liveLocks, type PlayedGame, type SeriesState, simulateRequest } from './series'
import type { LockedAction, MapSide, PatchChange, TeamSummary } from './types'

type SeriesConfig = SeriesState & DateWindow

interface SeriesContextValue {
  config: SeriesConfig
  /** Every champion already gone, by either team */
  burned: string[]
  /** What-if locks that can still happen */
  locks: LockedAction[]
  /** Resolved against the loaded dataset; null if unset or not in it */
  teams: Record<Side, TeamSummary | null>
  setTeam: (side: Side, teamId: string) => void
  setBestOf: (bestOf: 3 | 5) => void
  setWindow: (window: DateWindow) => void
  setExtraBurned: (champions: string[]) => void
  setPlayed: (played: PlayedGame[]) => void
  setDraft: (draft: Record<string, string>) => void
  setLocks: (locks: LockedAction[]) => void
  setSide: (game: number, side: MapSide) => void
  setPatchChanges: (patch: string, changes: PatchChange[]) => void
  clearSeries: () => void
}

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

const SeriesContext = createContext<SeriesContextValue | null>(null)

/** The series being prepared or played. Kept on this computer only, so it survives a closed browser. */
export function SeriesProvider({ children }: { children: ReactNode }) {
  const [config, setConfig] = useState(restore)
  const { data } = useTeams()

  useEffect(() => localStorage.setItem(STORAGE_KEY, JSON.stringify(config)), [config])

  const setTeam = useCallback(
    (side: Side, teamId: string) =>
      setConfig((c) =>
        c.teamIds[side] === teamId ? c : { ...c, ...FRESH_SERIES, teamIds: { ...c.teamIds, [side]: teamId } },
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

export function useSeries() {
  const ctx = useContext(SeriesContext)
  if (!ctx) throw new Error('useSeries must be used within SeriesProvider')
  return ctx
}

/**
 * The plan for the series as it stands, and the same series without the what-ifs.
 * Neither is requested until both teams exist in this dataset.
 */
export function useSeriesPlan() {
  const { config, teams } = useSeries()
  const info = useDataInfo()
  const request = teams.our && teams.opponent ? simulateRequest(config, info.data?.latest_patch) : null
  const assumes = request !== null && request.locks.length + request.patch_changes.length > 0
  const plan = useSimulation(request)
  const { data: base } = useSimulation(assumes ? { ...request, locks: [], patch_changes: [] } : null)
  // Without the patch there is nothing to ask for, so its failure is the plan's
  if (info.isError) return { ...plan, base, isError: true, error: info.error, refetch: info.refetch }
  return { ...plan, base }
}
