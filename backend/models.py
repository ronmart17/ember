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


class PlayerPool(BaseModel):
    player_id: str
    player_name: str
    team_id: str
    team_name: str
    role: str = "unknown"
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

class DataInfo(BaseModel):
    source: str  # "grid" or "synthetic"
    total_teams: int
    total_players: int
    total_games: int
    total_series: int
    total_draft_actions: int
    total_champions: int
