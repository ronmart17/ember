import { useQuery } from '@tanstack/react-query'
import { useMemo } from 'react'
import { api, type DateWindow } from './api'
import type { ChampionsResponse } from './types'

export const useTeams = () => useQuery({ queryKey: ['teams'], queryFn: api.getTeams })
export const useDataInfo = () => useQuery({ queryKey: ['info'], queryFn: api.getDataInfo })
export const useModelQuality = () => useQuery({ queryKey: ['model-quality'], queryFn: api.getModelQuality })
export const useMetaPulse = () => useQuery({ queryKey: ['meta-pulse'], queryFn: api.getMetaPulse })
export const usePatchWeight = () => useQuery({ queryKey: ['patch-weight'], queryFn: api.getPatchWeight })
export const useFearlessEffect = () => useQuery({ queryKey: ['fearless'], queryFn: api.getFearlessEffect })

export const usePools = (teamId: string, window: DateWindow) =>
  useQuery({ queryKey: ['pools', teamId, window], queryFn: () => api.getPools(teamId, window) })

export const useTendencies = (teamId: string, window: DateWindow) =>
  useQuery({ queryKey: ['tendencies', teamId, window], queryFn: () => api.getTendencies(teamId, window) })

export const useHeadToHead = (a: string, b: string, window: DateWindow) =>
  useQuery({ queryKey: ['head-to-head', a, b, window], queryFn: () => api.getHeadToHead(a, b, window) })

export const usePredictions = (teamId: string, burned: string[]) =>
  useQuery({
    queryKey: ['predictions', teamId, burned],
    queryFn: () => api.getPredictions(teamId, burned),
    // Keep the board on screen while it re-ranks after a burn, but never another team's
    placeholderData: (previous) => (previous?.team_id === teamId ? previous : undefined),
  })

/** Icon URL from the API's Data Dragon mapping, or null when the champion has no known key. */
export function championIconUrl(catalog: ChampionsResponse, name: string): string | null {
  const key = catalog.champions.find((c) => c.name === name)?.ddragon_key
  if (!key || !catalog.version) return null
  return `https://ddragon.leagueoflegends.com/cdn/${catalog.version}/img/champion/${key}.png`
}

export function useChampions() {
  const { data, isPending } = useQuery({ queryKey: ['champions'], queryFn: api.getChampions, staleTime: Infinity })
  return useMemo(
    () => ({
      isPending,
      names: data?.champions.map((c) => c.name) ?? [],
      iconUrl: (name: string) => (data ? championIconUrl(data, name) : null),
    }),
    [data, isPending],
  )
}
