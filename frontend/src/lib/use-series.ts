import { createContext, useContext } from 'react'
import type { DateWindow } from './api'
import { useDataInfo, useSimulation } from './queries'
import type { Side } from './scouting'
import { type PlayedGame, type SeriesState, simulateRequest } from './series'
import type { LockedAction, MapSide, PatchChange, TeamSummary } from './types'

export type SeriesConfig = SeriesState & DateWindow

export interface SeriesContextValue {
  config: SeriesConfig
  /** Every champion already gone, by either team */
  burned: string[]
  /** What-if locks that can still happen */
  locks: LockedAction[]
  /** Resolved against the loaded dataset; null if unset or not in it */
  teams: Record<Side, TeamSummary | null>
  setTeam: (side: Side, teamId: string) => void
  /** A new example series on every game in the data, in place of the current one */
  startExample: (our: string, opponent: string, bestOf: 3 | 5) => void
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

export const SeriesContext = createContext<SeriesContextValue | null>(null)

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
