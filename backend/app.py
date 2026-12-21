"""FastAPI application for Ember.

Launch:
    uvicorn backend.app:app --reload
    uvicorn backend.app:app --reload  # with EMBER_DEMO=1 for synthetic data
"""

from __future__ import annotations

import logging
import os
import pickle
from contextlib import asynccontextmanager
from typing import Any

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.models import (
    ChampionCount,
    ChampionStat,
    DataInfo,
    DraftTendencies,
    FearlessEffect,
    GameNumberShare,
    PlayerPool,
    PoolsResponse,
    TeamsResponse,
    TeamSummary,
)
from ember_data import config
from ember_data.pools import compute_fearless_effect, compute_player_pools, compute_team_tendencies

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# In-memory data store (loaded at startup)
# ---------------------------------------------------------------------------

_store: dict[str, Any] = {}


def _load_grid_data() -> None:
    """Load pre-built cache (parquet + pickle)."""
    cache_dir = config.CACHE_DIR
    if not (cache_dir / config.GAMES_PARQUET).exists():
        raise FileNotFoundError(
            f"Cache not found at {cache_dir}. Run `python -m ember_data` first."
        )

    _store["source"] = "grid"
    _store["games"] = {
        r["game_id"]: r
        for r in pd.read_parquet(cache_dir / config.GAMES_PARQUET).to_dict("records")
    }
    _store["rosters"] = pd.read_parquet(cache_dir / config.ROSTERS_PARQUET).to_dict("records")
    _store["teams"] = pd.read_parquet(cache_dir / config.TEAMS_PARQUET).to_dict("records")
    _store["players"] = pd.read_parquet(cache_dir / config.PLAYERS_PARQUET).to_dict("records")
    _store["characters"] = pd.read_parquet(cache_dir / config.CHARACTERS_PARQUET).to_dict("records")
    _store["drafts"] = pd.read_parquet(cache_dir / config.DRAFTS_PARQUET).to_dict("records")

    with open(cache_dir / config.POOLS_PICKLE, "rb") as f:
        _store["pools"] = pickle.load(f)
    with open(cache_dir / config.TENDENCIES_PICKLE, "rb") as f:
        _store["tendencies"] = pickle.load(f)
    with open(cache_dir / config.FEARLESS_PICKLE, "rb") as f:
        _store["fearless_effect"] = pickle.load(f)


def _load_synthetic_data() -> None:
    """Load synthetic demo data."""
    from ember_data.synthetic import generate_synthetic_data

    data = generate_synthetic_data()
    _store["source"] = "synthetic"
    _store.update(data)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load data on startup."""
    demo = os.environ.get("EMBER_DEMO", "").lower() in ("1", "true", "yes")
    if demo:
        logger.info("Loading synthetic demo data...")
        _load_synthetic_data()
    else:
        logger.info("Loading GRID cache data...")
        _load_grid_data()

    games = _store["games"]
    teams = _store["teams"]
    logger.info(
        "Data loaded: %d teams, %d games, source=%s",
        len(teams), len(games), _store["source"],
    )
    yield
    _store.clear()


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Ember API",
    description="Fearless Series War Room — draft scouting and simulation",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _find_team(team_id: str) -> dict | None:
    for t in _store["teams"]:
        if t["team_id"] == team_id:
            return t
    return None


def _team_ids_for(team_id: str) -> set[str]:
    """Return the set of IDs for a team (just {team_id} for now)."""
    return {team_id}


def _filter_pools_for_team(
    team_id: str,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict]:
    """Get player pools for a team, optionally filtered by date."""
    tids = _team_ids_for(team_id)

    if date_from or date_to:
        # Recompute from raw data with date filter
        rosters = [r for r in _store["rosters"] if r["team_id"] in tids]
        pools = compute_player_pools(rosters, _store["games"], date_from=date_from, date_to=date_to)
        # Merge in roles from pre-computed pools
        precomputed = _store.get("pools", {})
        for pid, pool in pools.items():
            if pid in precomputed:
                pool["role"] = precomputed[pid].get("role", "unknown")
        return list(pools.values())

    # Use pre-computed pools
    precomputed = _store.get("pools", {})
    return [p for p in precomputed.values() if p["team_id"] in tids]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/teams", response_model=TeamsResponse)
def get_teams():
    """List all teams."""
    teams = [
        TeamSummary(
            team_id=t["team_id"],
            name=t["name"],
            other_names=t.get("other_names", ""),
            series_count=int(t.get("series_count", 0)),
            events=t.get("events", ""),
            first_seen=t.get("first_seen", ""),
            last_seen=t.get("last_seen", ""),
        )
        for t in _store["teams"]
    ]
    return TeamsResponse(teams=teams, count=len(teams))


@app.get("/teams/{team_id}/pools", response_model=PoolsResponse)
def get_team_pools(
    team_id: str,
    date_from: str | None = Query(None, description="ISO date lower bound (inclusive)"),
    date_to: str | None = Query(None, description="ISO date upper bound (inclusive)"),
):
    """Get champion pools for all players of a team."""
    team = _find_team(team_id)
    if not team:
        raise HTTPException(404, f"Team {team_id} not found")

    pools = _filter_pools_for_team(team_id, date_from=date_from, date_to=date_to)
    if not pools:
        raise HTTPException(404, f"No pool data for team {team_id}")

    players = [
        PlayerPool(
            player_id=p["player_id"],
            player_name=p["player_name"],
            team_id=p["team_id"],
            team_name=p["team_name"],
            role=p.get("role", "unknown"),
            total_games=p["total_games"],
            unique_champions=p["unique_champions"],
            comfort_count=p["comfort_count"],
            champions=[ChampionStat(**c) for c in p["champions"]],
        )
        for p in sorted(pools, key=lambda x: -x["total_games"])
    ]

    total = sum(p.total_games for p in players)
    return PoolsResponse(
        team_id=team_id,
        team_name=team["name"],
        players=players,
        total_team_games=total,
    )


@app.get("/teams/{team_id}/draft-tendencies", response_model=DraftTendencies)
def get_draft_tendencies(
    team_id: str,
    date_from: str | None = Query(None, description="ISO date lower bound (inclusive)"),
    date_to: str | None = Query(None, description="ISO date upper bound (inclusive)"),
):
    """Get draft tendencies (bans, first-rotation picks, opponent bans) for a team."""
    team = _find_team(team_id)
    if not team:
        raise HTTPException(404, f"Team {team_id} not found")

    tids = _team_ids_for(team_id)

    if date_from or date_to:
        # Recompute with date filter
        tend = compute_team_tendencies(
            _store["drafts"], _store["games"], tids,
            date_from=date_from, date_to=date_to,
        )
    else:
        tend = _store.get("tendencies", {}).get(team_id)
        if not tend:
            tend = compute_team_tendencies(_store["drafts"], _store["games"], tids)

    return DraftTendencies(
        team_ids=tend["team_ids"],
        game_count=tend["game_count"],
        bans=[ChampionCount(**b) for b in tend["bans"]],
        first_rotation_picks=[ChampionCount(**p) for p in tend["first_rotation_picks"]],
        opponent_bans=[ChampionCount(**b) for b in tend["opponent_bans"]],
        pick_order_by_game_number={
            gn: [ChampionCount(**c) for c in picks]
            for gn, picks in tend["pick_order_by_game_number"].items()
        },
        blue_side_picks=[ChampionCount(**p) for p in tend.get("blue_side_picks", [])],
        red_side_picks=[ChampionCount(**p) for p in tend.get("red_side_picks", [])],
    )


@app.get("/meta/fearless-effect", response_model=FearlessEffect)
def get_fearless_effect(
    date_from: str | None = Query(None, description="ISO date lower bound (inclusive)"),
    date_to: str | None = Query(None, description="ISO date upper bound (inclusive)"),
):
    """Get the Fearless effect analysis (meta champion share by game number)."""
    if date_from or date_to:
        fearless = compute_fearless_effect(
            _store["drafts"], _store["games"],
            date_from=date_from, date_to=date_to,
        )
    else:
        fearless = _store["fearless_effect"]

    return FearlessEffect(
        top_n=fearless["top_n"],
        top_champions=fearless["top_champions"],
        by_game_number={
            int(gn): GameNumberShare(**data)
            for gn, data in fearless["by_game_number"].items()
        },
    )


@app.get("/meta/info", response_model=DataInfo)
def get_data_info():
    """Get metadata about the loaded dataset."""
    games = _store["games"]
    series_ids = {g["series_id"] for g in games.values()}
    return DataInfo(
        source=_store["source"],
        total_teams=len(_store["teams"]),
        total_players=len(_store.get("players", [])),
        total_games=len(games),
        total_series=len(series_ids),
        total_draft_actions=len(_store.get("drafts", [])),
        total_champions=len(_store.get("characters", [])),
    )
