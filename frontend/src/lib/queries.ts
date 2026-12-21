import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useMemo } from 'react'
import { api, type DateWindow } from './api'
import type { ChampionsResponse, SimulateRequest } from './types'

export const useTeams = () => useQuery({ queryKey: ['teams'], queryFn: api.getTeams })
export const useDataInfo = () => useQuery({ queryKey: ['info'], queryFn: api.getDataInfo })
export const useModelQuality = () => useQuery({ queryKey: ['model-quality'], queryFn: api.getModelQuality })
export const useBacktest = (enabled: boolean) => useQuery({ queryKey: ['backtest'], queryFn: api.getBacktest, enabled })
export const useMetaPulse = () => useQuery({ queryKey: ['meta-pulse'], queryFn: api.getMetaPulse })
export const usePatchWeight = () => useQuery({ queryKey: ['patch-weight'], queryFn: api.getPatchWeight })
export const useFearlessEffect = () => useQuery({ queryKey: ['fearless'], queryFn: api.getFearlessEffect })

export const usePools = (teamId: string, window: DateWindow) =>
  useQuery({ queryKey: ['pools', teamId, window], queryFn: () => api.getPools(teamId, window) })

export const useTendencies = (teamId: string, window: DateWindow) =>
  useQuery({ queryKey: ['tendencies', teamId, window], queryFn: () => api.getTendencies(teamId, window) })

export const useHeadToHead = (a: string, b: string, window: DateWindow) =>
  useQuery({ queryKey: ['head-to-head', a, b, window], queryFn: () => api.getHeadToHead(a, b, window) })

/** `scrims`: count our ledger in. Only for our own team. */
export const usePredictions = (teamId: string, burned: string[], scrims = false) =>
  useQuery({
    queryKey: ['predictions', teamId, burned, scrims],
    queryFn: () => api.getPredictions(teamId, burned, scrims),
    // Keep the board on screen while it re-ranks after a burn, but never another team's
    placeholderData: (previous) => (previous?.team_id === teamId ? previous : undefined),
  })

export const useScrims = (teamId: string) =>
  useQuery({ queryKey: ['scrims', teamId], queryFn: () => api.getScrims(teamId) })

/** Any change to the ledger. Everything that counts scrims is asked for again. */
export function useScrimChange<T>(change: (input: T) => Promise<unknown>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: change,
    onSettled: () =>
      Promise.all(['scrims', 'predictions', 'simulate'].map((key) => client.invalidateQueries({ queryKey: [key] }))),
  })
}

/** Null while a series is not ready to simulate, or has no games left. */
export const useSimulation = (request: SimulateRequest | null) =>
  useQuery({
    queryKey: ['simulate', request?.our_team_id, request?.opponent_team_id, request],
    queryFn: () => api.simulate(request!),
    enabled: request !== null,
    // Keep the plan readable while a change is simulated, but never another pairing's
    placeholderData: (previous, query) =>
      query?.queryKey[1] === request?.our_team_id && query?.queryKey[2] === request?.opponent_team_id
        ? previous
        : undefined,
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
