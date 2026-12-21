"""Pydantic response models for the Ember API."""

from __future__ import annotations

from pydantic import BaseModel

# ---------------------------------------------------------------------------
# Teams
# ---------------------------------------------------------------------------

class TeamSummary(BaseModel):
    team_id: str
    name: str
    other_names: str = ""
    series_count: int
    events: str = ""
    first_seen: str = ""
    last_seen: str = ""


class TeamsResponse(BaseModel):
    teams: list[TeamSummary]
    count: int


# ---------------------------------------------------------------------------
# Player pools
# ---------------------------------------------------------------------------

class ChampionStat(BaseModel):
    champion: str
    champion_id: str = ""
    games: int
    wins: int
    win_rate: float
    last_played: str = ""


class PlayerPool(BaseModel):
    player_id: str
    player_name: str
    team_id: str
    team_name: str
    role: str = "unknown"
    in_lineup: bool = False  # played the team's most recent game
    total_games: int
    unique_champions: int
    comfort_count: int
    champions: list[ChampionStat]


class PoolsResponse(BaseModel):
    team_id: str
    team_name: str
    players: list[PlayerPool]
    total_team_games: int


# ---------------------------------------------------------------------------
# Next-game predictions
# ---------------------------------------------------------------------------

class ChampionPrediction(BaseModel):
    champion: str
    probability: float


class RecentPick(BaseModel):
    champion: str
    game_number: int


class PlayerPrediction(BaseModel):
    player_id: str
    total_games: int
    effective_games: float  # recency-weighted sample behind the prediction
    predictions: list[ChampionPrediction]
    last_series_picks: list[RecentPick]
    note: str | None = None  # margin note, only when something stands out
    note_detail: str | None = None  # the counts behind it


class Meeting(BaseModel):
    series_id: str
    date: str
    games: int
    wins_a: int
    wins_b: int


class SharedPick(BaseModel):
    champion: str
    picks_a: int
    picks_b: int
    wins: int  # games won by whichever team had it


class HeadToHead(BaseModel):
    team_a: str
    team_b: str
    games: int
    series_wins_a: int
    series_wins_b: int
    game_wins_a: int
    game_wins_b: int
    meetings: list[Meeting]  # newest first
    champions: list[SharedPick]  # most picked first


class LatestSeries(BaseModel):
    date: str
    opponent_name: str
    games: int


class PredictionsResponse(BaseModel):
    team_id: str
    mode: str  # "series_aware"
    burned: list[str]
    half_life_days: float
    alpha: float
    latest_series: LatestSeries | None
    players: list[PlayerPrediction]


# ---------------------------------------------------------------------------
# Draft tendencies
# ---------------------------------------------------------------------------

class ChampionCount(BaseModel):
    champion: str
    count: int


class DraftTendencies(BaseModel):
    team_ids: list[str]
    game_count: int
    bans: list[ChampionCount]
    first_rotation_picks: list[ChampionCount]
    opponent_bans: list[ChampionCount]
    pick_order_by_game_number: dict[int, list[ChampionCount]]
    blue_side_picks: list[ChampionCount] = []
    red_side_picks: list[ChampionCount] = []


# ---------------------------------------------------------------------------
# Fearless effect
# ---------------------------------------------------------------------------

class GameNumberShare(BaseModel):
    mean_share: float
    sample_size: int


class FearlessEffect(BaseModel):
    top_n: int
    top_champions: list[str]
    by_game_number: dict[int, GameNumberShare]


# ---------------------------------------------------------------------------
# Meta
# ---------------------------------------------------------------------------

class ChampionMapping(BaseModel):
    name: str
    ddragon_key: str | None  # None: no icon known, show initials
    tags: list[str] = []


class ChampionsResponse(BaseModel):
    version: str
    champions: list[ChampionMapping]


class DataInfo(BaseModel):
    source: str  # "grid" or "synthetic"
    total_teams: int
    total_players: int
    total_games: int
    total_series: int
    total_draft_actions: int
    total_champions: int
    first_game: str
    last_game: str
    latest_patch: str


class PulseChange(BaseModel):
    champion: str
    picks: int
    rate: float
    previous_picks: int
    previous_rate: float
    teams: int  # teams that picked it on the current patch


class MetaPulse(BaseModel):
    patch: str
    games: int
    teams: int
    previous_patches: list[str]  # oldest first
    previous_games: int
    enough_data: bool
    changes: list[PulseChange]  # clearest change first


class PatchComparison(BaseModel):
    top5: float
    change: float
    ci: list[float]
    n: int


class PatchTrial(BaseModel):
    multiplier: float
    tuning: dict[str, PatchComparison]  # by prediction mode
    check: dict[str, PatchComparison]


class PatchWeightResult(BaseModel):
    kept: bool
    best_multiplier: float
    split_date: str
    half_life: float
    baseline: dict[str, dict[str, float]]
    trials: list[PatchTrial]


class ModelQuality(BaseModel):
    """Headline accuracy, Ember vs the strongest baseline under identical masking."""

    available: bool
    mode: str = "series_aware"
    baseline_name: str = "player_most_played"
    ember_top5: float | None = None
    ember_top5_ci: list[float] | None = None
    baseline_top5: float | None = None
    baseline_top5_ci: list[float] | None = None
    n: int = 0
    series: int = 0
    start_date: str | None = None


# ---------------------------------------------------------------------------
# Simulation (Phase 2)
# ---------------------------------------------------------------------------

class SimulateRequest(BaseModel):
    blue_team_id: str
    red_team_id: str
    best_of: int = 5
    n_sims: int = 5000
    seed: int | None = 42
    pre_burned: list[str] = []
    locked_games: dict[int, dict[int, list[str]]] = {}  # {game_num: {seq: [action, champ]}}


class PoolHealthEntry(BaseModel):
    mean_available: float
    pct_gte_3: float
    pct_gte_5: float


class BurnProbEntry(BaseModel):
    champion: str
    probability: float


class Recommendation(BaseModel):
    type: str  # "save" / "burn" / "ban"
    champion: str
    reason: str
    player: str | None = None
    role: str | None = None
    propensity: float | None = None
    late_burn_prob: float | None = None
    burn_probability_g1: float | None = None
    target_player: str | None = None
    target_role: str | None = None
    opponent_propensity: float | None = None
    opponent_pool_depth: int | None = None


class SimulateResponse(BaseModel):
    n_sims: int
    best_of: int
    seed: int | None
    elapsed_s: float
    burn_probs: dict[int, list[BurnProbEntry]]
    pool_health: dict[int, dict[str, PoolHealthEntry]]
    recommendations: list[Recommendation]
    role_fallbacks: int
    role_fallback_rate: float


# ---------------------------------------------------------------------------
# Backtest (Phase 2)
# ---------------------------------------------------------------------------

class MetricsSummary(BaseModel):
    n: int
    top1: float
    top3: float
    top5: float
    log_loss: float


class CIRange(BaseModel):
    top1: list[float]
    top3: list[float]
    top5: list[float]
    log_loss: list[float]


class CalibrationBin(BaseModel):
    bin: int
    bin_range: str
    mean_predicted: float
    actual_hit_rate: float
    count: int


class ModelBacktestResult(BaseModel):
    overall: MetricsSummary
    by_game_number: dict[int, MetricsSummary]
    calibration: list[CalibrationBin]
    ci_95: CIRange


class BacktestSection(BaseModel):
    type: str
    results: dict[str, ModelBacktestResult]
    elapsed_s: float
    params: dict[str, float]
    split_date: str | None = None
    train_games: int | None = None
    test_games: int | None = None
    test_player_games: int | None = None
    start_date: str | None = None
    total_series: int | None = None
    total_refits: int | None = None
    total_player_games: int | None = None


class BacktestResponse(BaseModel):
    holdout: BacktestSection
    walk_forward: BacktestSection
