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
  player_name: string;
  role: string;
  /** One of the current five */
  in_lineup: boolean;
  total_games: number;
  effective_games: number;
  /** Scrims counted in, for our own team */
  scrims: number;
  predictions: { champion: string; probability: number; official_probability: number }[];
  last_series_picks: { champion: string; game_number: number }[];
  /** Share of their usual picks not burned in this series */
  pool_left: number;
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

export type MapSide = 'blue' | 'red';
export type TeamKey = 'our' | 'opponent';

export interface LockedAction {
  game: number;
  team: TeamKey;
  action: 'pick' | 'ban';
  champion: string;
  /** Picks only */
  player_id?: string;
}

export interface PatchChange {
  champion: string;
  direction: 'buff' | 'nerf';
  strength: 'light' | 'strong';
}

export interface SimulateRequest {
  our_team_id: string;
  opponent_team_id: string;
  best_of: 3 | 5;
  next_game: number;
  our_sides: Record<number, MapSide>;
  burned: string[];
  locks: LockedAction[];
  patch_changes: PatchChange[];
}

export interface PlanItem {
  type: 'burn' | 'save' | 'ban';
  champion: string;
  player_id: string;
  player_name: string;
  reason: string;
  detail: string;
  /** hidden: never played on stage. comfort: only scrims make it a comfort pick */
  scrim: 'hidden' | 'comfort' | null;
}

export interface GamePlan {
  game: number;
  our_side: MapSide;
  items: PlanItem[];
}

export interface PlayerPoolHealth {
  player_id: string;
  player_name: string;
  role: string;
  team: TeamKey;
  comfort_total: number;
  /** Part of the total */
  comfort_from_scrims: number;
  games: { game: number; pool_left: number; comfort_left: number; at_least_3: number }[];
}

export interface SimulateResponse {
  n_sims: number;
  elapsed_s: number;
  patch: string;
  games: GamePlan[];
  pool_health: PlayerPoolHealth[];
  burned_before_last: { champion: string; by_us: number; by_them: number }[];
  comfort_with_plan: number;
  comfort_without_plan: number;
  comfort_by_game: { game: number; with_plan: number; without_plan: number }[];
  adjustments: { champion: string; direction: 'buff' | 'nerf'; multiplier: number; games_seen: number }[];
  /** Ours. The simulated opponent does not know them */
  scrims_used: number;
}

export type PredictionMode = 'naive' | 'series_aware' | 'in_draft';
export type Method = 'ember' | 'player_most_played' | 'global_popularity';

export interface Metrics {
  n: number;
  top1: number;
  top3: number;
  top5: number;
  log_loss: number;
}

interface MeasuredResult {
  overall: Metrics;
  ci_95: { top5: [number, number] };
}

export interface BacktestSection {
  results: Record<
    `${Method}__${PredictionMode}`,
    MeasuredResult & {
      by_game_number: Record<string, Metrics>;
      calibration: { low: number; high: number; mean_predicted: number; observed: number; count: number; picks: number }[];
    }
  >;
  start_date: string | null;
  split_date: string | null;
  total_series: number | null;
  after_tuning: {
    since: string;
    series: number;
    results: Record<`${Method}__${PredictionMode}`, MeasuredResult>;
  } | null;
}

export interface BacktestResponse {
  holdout: BacktestSection;
  walk_forward: BacktestSection;
}

export interface ScrimInput {
  player_id: string;
  champion: string;
  /** YYYY-MM-DD */
  played_on: string;
  won: boolean;
  comfort: number;
}

export interface ScrimEntry extends ScrimInput {
  id: number;
  player_name: string;
}

export interface ScrimPoolRow {
  player_id: string;
  player_name: string;
  champion: string;
  official_games: number;
  official_wins: number;
  scrim_games: number;
  scrim_wins: number;
  mean_comfort: number;
  official_probability: number;
  probability: number;
  comfort_from_scrims: boolean;
}

export interface ScrimsResponse {
  /** Official games per scrim at comfort 3 */
  weight: number;
  /** Newest first */
  entries: ScrimEntry[];
  pool: ScrimPoolRow[];
}

export interface ScrimCsvRow {
  line: number;
  text: string;
  entry: ScrimInput | null;
  player_name: string | null;
  error: string | null;
  duplicate: boolean;
}
