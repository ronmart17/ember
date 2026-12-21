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
    BacktestResponse,
    BacktestSection,
    BurnProbEntry,
    CalibrationBin,
    ChampionCount,
    ChampionStat,
    CIRange,
    DataInfo,
    DraftTendencies,
    FearlessEffect,
    GameNumberShare,
    MetricsSummary,
    ModelBacktestResult,
    PlayerPool,
    PoolHealthEntry,
    PoolsResponse,
    Recommendation,
    SimulateRequest,
    SimulateResponse,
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

    # Phase 2: load model artefacts if available
    backtest_path = cache_dir / config.BACKTEST_PICKLE
    if backtest_path.exists():
        with open(backtest_path, "rb") as f:
            _store["backtest"] = pickle.load(f)

    tuning_path = cache_dir / config.TUNING_PICKLE
    if tuning_path.exists():
        with open(tuning_path, "rb") as f:
            _store["tuning"] = pickle.load(f)

    # Load champion mapping for simulation
    import json
    champ_map_path = cache_dir / config.CHAMPION_MAP_JSON
    if champ_map_path.exists():
        with open(champ_map_path) as f:
            data = json.load(f)
            _store["grid_to_ddragon"] = data.get("champions", data)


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


# ---------------------------------------------------------------------------
# Phase 2 endpoints
# ---------------------------------------------------------------------------

@app.post("/simulate", response_model=SimulateResponse)
def simulate_series_endpoint(req: SimulateRequest):
    """Run a Monte Carlo series simulation between two teams."""
    from ember_model.propensity import BanModel, EmberPropensityModel, build_champion_index
    from ember_model.series_sim import simulate_series

    blue_team = _find_team(req.blue_team_id)
    red_team = _find_team(req.red_team_id)
    if not blue_team:
        raise HTTPException(404, f"Blue team {req.blue_team_id} not found")
    if not red_team:
        raise HTTPException(404, f"Red team {req.red_team_id} not found")

    pools = _store.get("pools", {})
    player_roles = {pid: p.get("role", "unknown") for pid, p in pools.items()}

    # Get players for each team
    blue_players = [
        (pid, p.get("role", "unknown"))
        for pid, p in pools.items()
        if p["team_id"] == req.blue_team_id and p.get("role", "unknown") != "unknown"
    ][:5]
    red_players = [
        (pid, p.get("role", "unknown"))
        for pid, p in pools.items()
        if p["team_id"] == req.red_team_id and p.get("role", "unknown") != "unknown"
    ][:5]

    if len(blue_players) < 5 or len(red_players) < 5:
        raise HTTPException(400, "Both teams need at least 5 players with known roles")

    champion_index = build_champion_index(_store["rosters"], _store["games"])
    grid_to_ddragon = _store.get("grid_to_ddragon", {})

    # Get tuned params
    tuning = _store.get("tuning", {})
    hl = tuning.get("best_half_life", 90)
    alpha = tuning.get("best_alpha", 5.0)

    # Fit models
    model = EmberPropensityModel(half_life=hl, alpha=alpha)
    model.fit(_store["rosters"], _store["games"], player_roles, champion_index=champion_index)

    ban_model = BanModel()
    ban_model.fit(_store["drafts"], _store["games"], champion_index)

    # Convert locked_games format
    locked = {}
    for gn_str, actions in req.locked_games.items():
        gn = int(gn_str)
        locked[gn] = {int(seq): (a[0], a[1]) for seq, a in actions.items()}

    result = simulate_series(
        model, model, blue_players, red_players,
        champion_index, grid_to_ddragon,
        n_sims=min(req.n_sims, 10000),
        best_of=req.best_of,
        seed=req.seed,
        ban_model=ban_model,
        blue_team_id=req.blue_team_id,
        red_team_id=req.red_team_id,
        locked_games=locked,
        pre_burned=set(req.pre_burned),
    )

    return SimulateResponse(
        n_sims=result["n_sims"],
        best_of=result["best_of"],
        seed=result["seed"],
        elapsed_s=result["elapsed_s"],
        burn_probs={
            g: [BurnProbEntry(champion=c, probability=p) for c, p in entries]
            for g, entries in result["burn_probs"].items()
        },
        pool_health={
            g: {pid: PoolHealthEntry(**data) for pid, data in players.items()}
            for g, players in result["pool_health"].items()
        },
        recommendations=[Recommendation(**r) for r in result["recommendations"]],
        role_fallbacks=result["role_fallbacks"],
        role_fallback_rate=result["role_fallback_rate"],
    )


@app.get("/backtest", response_model=BacktestResponse)
def get_backtest():
    """Get pre-computed backtest results."""
    bt = _store.get("backtest")
    if not bt:
        raise HTTPException(404, "Backtest not computed. Run `python -m ember_model --backtest` first.")

    def _section(data: dict) -> BacktestSection:
        results = {}
        for name, model_data in data["results"].items():
            results[name] = ModelBacktestResult(
                overall=MetricsSummary(**model_data["overall"]),
                by_game_number={
                    int(gn): MetricsSummary(**metrics)
                    for gn, metrics in model_data["by_game_number"].items()
                },
                calibration=[CalibrationBin(**b) for b in model_data["calibration"]],
                ci_95=CIRange(**model_data["ci_95"]),
            )
        return BacktestSection(
            type=data["type"],
            results=results,
            elapsed_s=data["elapsed_s"],
            params=data["params"],
            split_date=data.get("split_date"),
            train_games=data.get("train_games"),
            test_games=data.get("test_games"),
            test_player_games=data.get("test_player_games"),
            start_date=data.get("start_date"),
            total_series=data.get("total_series"),
            total_refits=data.get("total_refits"),
            total_player_games=data.get("total_player_games"),
        )

    return BacktestResponse(
        holdout=_section(bt["holdout"]),
        walk_forward=_section(bt["walk_forward"]),
    )
