"""Pydantic response models for the Ember API."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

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
    official_probability: float  # without our scrims


class RecentPick(BaseModel):
    champion: str
    game_number: int


class PlayerPrediction(BaseModel):
    player_id: str
    player_name: str
    role: str
    in_lineup: bool  # one of the current five
    total_games: int
    effective_games: float  # recency-weighted sample behind the prediction
    predictions: list[ChampionPrediction]
    last_series_picks: list[RecentPick]
    scrims: int = 0  # scrims counted in
    pool_left: float  # share of their usual picks not burned in this series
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

Side = Literal["blue", "red"]
TeamName = Literal["our", "opponent"]


class LockedAction(BaseModel):
    game: int = Field(ge=1, le=5)
    team: TeamName
    action: Literal["pick", "ban"]
    champion: str
    player_id: str | None = None  # required for picks


class PatchChange(BaseModel):
    """Coach input, not validated."""

    champion: str
    direction: Literal["buff", "nerf"]
    strength: Literal["light", "strong"]


class SimulateRequest(BaseModel):
    our_team_id: str
    opponent_team_id: str
    best_of: Literal[3, 5] = 5
    next_game: int = Field(default=1, ge=1, le=5)
    our_sides: dict[int, Side] = {}  # by game; blue in odd games unless stated
    burned: list[str] = []
    locks: list[LockedAction] = []
    patch_changes: list[PatchChange] = []
    n_sims: int = Field(default=5000, ge=100, le=10000)
    seed: int | None = 42


class PlanItem(BaseModel):
    type: Literal["burn", "save", "ban"]
    champion: str
    player_id: str  # ours for burn and save, theirs for ban
    player_name: str
    reason: str
    detail: str
    # hidden: ours and never played on stage. comfort: only scrims make it a comfort pick
    scrim: Literal["hidden", "comfort"] | None = None


class GamePlan(BaseModel):
    game: int
    our_side: Side
    items: list[PlanItem]


class PoolAtGame(BaseModel):
    game: int
    pool_left: float  # share of the player's usual picks not burned when the game starts
    comfort_left: float  # comfort champions not burned, on average
    at_least_3: float  # chance of 3 or more comfort champions left


class PlayerPoolHealth(BaseModel):
    player_id: str
    player_name: str
    role: str
    team: TeamName
    comfort_total: int
    comfort_from_scrims: int = 0  # part of the total
    games: list[PoolAtGame]


class BurnForecast(BaseModel):
    champion: str
    by_us: float
    by_them: float


class PatchAdjustment(BaseModel):
    champion: str
    direction: Literal["buff", "nerf"]
    multiplier: float  # after fading
    games_seen: int  # games on the patch with it picked or banned


class ComfortAtGame(BaseModel):
    game: int
    with_plan: float
    without_plan: float


class SimulateResponse(BaseModel):
    n_sims: int
    seed: int | None
    elapsed_s: float
    patch: str
    games: list[GamePlan]
    pool_health: list[PlayerPoolHealth]
    burned_before_last: list[BurnForecast]  # likeliest first
    comfort_with_plan: float  # share of our picks that are comfort champions
    comfort_without_plan: float
    comfort_by_game: list[ComfortAtGame]
    adjustments: list[PatchAdjustment]
    scrims_used: int  # ours. The simulated opponent does not know them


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
    low: float
    high: float
    mean_predicted: float
    observed: float  # how often those champions were really picked
    count: int  # player and champion pairs with a chance in this range
    picks: int


class ModelBacktestResult(BaseModel):
    overall: MetricsSummary
    by_game_number: dict[int, MetricsSummary]
    calibration: list[CalibrationBin]
    ci_95: CIRange


class SubsetResult(BaseModel):
    overall: MetricsSummary
    ci_95: CIRange


class AfterTuning(BaseModel):
    """The same walk-forward, only on series later than the data the settings were chosen on."""

    since: str
    series: int
    results: dict[str, SubsetResult]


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
    after_tuning: AfterTuning | None = None


class BacktestResponse(BaseModel):
    holdout: BacktestSection
    walk_forward: BacktestSection


# ---------------------------------------------------------------------------
# Scrim ledger
# ---------------------------------------------------------------------------

class ScrimInput(BaseModel):
    player_id: str
    champion: str
    played_on: date
    won: bool
    comfort: int = Field(default=3, ge=1, le=5)


class ScrimEntry(BaseModel):
    id: int
    player_id: str
    player_name: str
    champion: str
    played_on: str
    won: bool
    comfort: int


class ScrimPoolRow(BaseModel):
    """One champion of one player, on stage and in scrims."""

    player_id: str
    player_name: str
    champion: str
    official_games: int
    official_wins: int
    scrim_games: int
    scrim_wins: int
    mean_comfort: float
    official_probability: float
    probability: float  # with the scrims
    comfort_from_scrims: bool  # a comfort pick only because of them


class ScrimsResponse(BaseModel):
    weight: float  # official games per scrim at comfort 3
    entries: list[ScrimEntry]  # newest first
    pool: list[ScrimPoolRow]


class ScrimIds(BaseModel):
    ids: list[int]


class ScrimWeight(BaseModel):
    weight: float = Field(ge=0, le=1)


class ScrimCsv(BaseModel):
    csv: str = Field(max_length=1_000_000)
    include_duplicates: bool = False


class ScrimCsvRow(BaseModel):
    line: int
    text: str
    entry: ScrimInput | None
    player_name: str | None
    error: str | None
    duplicate: bool


class ScrimPreview(BaseModel):
    rows: list[ScrimCsvRow]
