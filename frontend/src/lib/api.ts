import type {
  BacktestResponse,
  ChampionsResponse,
  DataInfo,
  DraftTendencies,
  FearlessEffect,
  HeadToHead,
  MetaPulse,
  ModelQuality,
  PatchWeightResult,
  PoolsResponse,
  PredictionsResponse,
  SimulateRequest,
  SimulateResponse,
  TeamsResponse,
} from './types'

const BASE = import.meta.env.VITE_API_URL ?? ''

export interface DateWindow {
  dateFrom?: string
  dateTo?: string
}

export const REFUSED = 'Refused'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}/api${path}`, init)
  if (!res.ok) {
    const detail: unknown = (await res.json().catch(() => null))?.detail
    // A refusal explains itself; anything else is a fault worth checking the server for
    if (typeof detail === 'string') throw Object.assign(new Error(detail), { name: REFUSED })
    throw new Error(`The API answered ${res.status} ${res.statusText}`)
  }
  return res.json()
}

function get<T>(path: string, params = new URLSearchParams()): Promise<T> {
  const query = params.toString()
  return request(`${path}${query && `?${query}`}`)
}

function windowParams({ dateFrom, dateTo }: DateWindow) {
  const params = new URLSearchParams()
  if (dateFrom) params.set('date_from', dateFrom)
  if (dateTo) params.set('date_to', dateTo)
  return params
}

const team = (id: string) => `/teams/${encodeURIComponent(id)}`

export const api = {
  getTeams: () => get<TeamsResponse>('/teams'),
  getPools: (id: string, window: DateWindow) => get<PoolsResponse>(`${team(id)}/pools`, windowParams(window)),
  getTendencies: (id: string, window: DateWindow) =>
    get<DraftTendencies>(`${team(id)}/draft-tendencies`, windowParams(window)),
  getPredictions: (id: string, burned: string[]) =>
    get<PredictionsResponse>(`${team(id)}/predictions`, new URLSearchParams(burned.map((c) => ['burned', c]))),
  getHeadToHead: (a: string, b: string, window: DateWindow) => {
    const params = windowParams(window)
    params.set('team_a', a)
    params.set('team_b', b)
    return get<HeadToHead>('/head-to-head', params)
  },
  getFearlessEffect: () => get<FearlessEffect>('/meta/fearless-effect'),
  getDataInfo: () => get<DataInfo>('/meta/info'),
  getMetaPulse: () => get<MetaPulse>('/meta/pulse'),
  getPatchWeight: () => get<PatchWeightResult | null>('/meta/patch-weight'),
  simulate: (body: SimulateRequest) =>
    request<SimulateResponse>('/simulate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  getBacktest: () => get<BacktestResponse>('/backtest'),
  getModelQuality: () => get<ModelQuality>('/meta/model-quality'),
  getChampions: () => get<ChampionsResponse>('/champions'),
}
