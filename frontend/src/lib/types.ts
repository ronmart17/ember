export interface TeamSummary {
  team_id: string;
  name: string;
  other_names: string;
  series_count: number;
  events: string;
  first_seen: string;
  last_seen: string;
}

export interface TeamsResponse {
  teams: TeamSummary[];
  count: number;
}

export interface ChampionStat {
  champion: string;
  champion_id: string;
  games: number;
  wins: number;
  win_rate: number;
  last_played: string;
}

export interface PlayerPool {
  player_id: string;
  player_name: string;
  team_id: string;
  team_name: string;
  role: string;
  in_lineup: boolean;
  total_games: number;
  unique_champions: number;
  comfort_count: number;
  champions: ChampionStat[];
}

export interface PoolsResponse {
  team_id: string;
  team_name: string;
  players: PlayerPool[];
  total_team_games: number;
}

export interface ChampionCount {
  champion: string;
  count: number;
}

export interface DraftTendencies {
  team_ids: string[];
  game_count: number;
  bans: ChampionCount[];
  first_rotation_picks: ChampionCount[];
  opponent_bans: ChampionCount[];
  pick_order_by_game_number: Record<string, ChampionCount[]>;
  blue_side_picks: ChampionCount[];
  red_side_picks: ChampionCount[];
}

export interface GameNumberShare {
  mean_share: number;
  sample_size: number;
}

export interface FearlessEffect {
  top_n: number;
  top_champions: string[];
  by_game_number: Record<string, GameNumberShare>;
}

export interface DataInfo {
  source: 'grid' | 'synthetic';
  total_teams: number;
  total_players: number;
  total_games: number;
  total_series: number;
  total_draft_actions: number;
  total_champions: number;
  first_game: string;
  last_game: string;
  latest_patch: string;
}

export interface MetaPulse {
  patch: string;
  games: number;
  teams: number;
  /** Oldest first */
  previous_patches: string[];
  previous_games: number;
  enough_data: boolean;
  /** Clearest change first */
  changes: {
    champion: string;
    picks: number;
    rate: number;
    previous_picks: number;
    previous_rate: number;
    teams: number;
  }[];
}

export type MeasuredMode = 'series_aware' | 'in_draft';

/** Rates and changes are fractions, not points */
export interface PatchComparison {
  top5: number;
  change: number;
  ci: [number, number];
  n: number;
}

export interface PatchWeightResult {
  kept: boolean;
  best_multiplier: number;
  split_date: string;
  half_life: number;
  baseline: Record<'tuning' | 'check', Record<MeasuredMode, number>>;
  trials: {
    multiplier: number;
    tuning: Record<MeasuredMode, PatchComparison>;
    check: Record<MeasuredMode, PatchComparison>;
  }[];
}

export interface ChampionMapping {
  name: string;
  /** null: no icon known. Never derive a key from the name. */
  ddragon_key: string | null;
  tags: string[];
}

export interface ChampionsResponse {
  version: string;
  champions: ChampionMapping[];
}

export interface ModelQuality {
  available: boolean;
  mode: string;
  baseline_name: string;
  ember_top5: number | null;
  ember_top5_ci: number[] | null;
  baseline_top5: number | null;
  baseline_top5_ci: number[] | null;
  n: number;
  series: number;
  start_date: string | null;
}

export interface HeadToHead {
  team_a: string;
  team_b: string;
  games: number;
  series_wins_a: number;
  series_wins_b: number;
  game_wins_a: number;
  game_wins_b: number;
  /** Newest first */
  meetings: { series_id: string; date: string; games: number; wins_a: number; wins_b: number }[];
  /** Most picked first; wins are for whichever team had the champion */
  champions: { champion: string; picks_a: number; picks_b: number; wins: number }[];
}

export interface PlayerPrediction {
  player_id: string;
  total_games: number;
  effective_games: number;
  predictions: { champion: string; probability: number }[];
  last_series_picks: { champion: string; game_number: number }[];
  note: string | null;
  note_detail: string | null;
}

export interface LatestSeries {
  date: string;
  opponent_name: string;
  games: number;
}

export interface PredictionsResponse {
  team_id: string;
  mode: string;
  burned: string[];
  half_life_days: number;
  alpha: number;
  latest_series: LatestSeries | null;
  players: PlayerPrediction[];
}
