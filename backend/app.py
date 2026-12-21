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
from typing import Annotated, Any

import pandas as pd
from fastapi import APIRouter, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.models import (
    BacktestResponse,
    BacktestSection,
    BurnProbEntry,
    CalibrationBin,
    ChampionCount,
    ChampionMapping,
    ChampionPrediction,
    ChampionsResponse,
    ChampionStat,
    CIRange,
    DataInfo,
    DraftTendencies,
    FearlessEffect,
    GameNumberShare,
    HeadToHead,
    LatestSeries,
    MetaPulse,
    MetricsSummary,
    ModelBacktestResult,
    ModelQuality,
    PatchWeightResult,
    PlayerPool,
    PlayerPrediction,
    PoolHealthEntry,
    PoolsResponse,
    PredictionsResponse,
    RecentPick,
    Recommendation,
    SimulateRequest,
    SimulateResponse,
    TeamsResponse,
    TeamSummary,
)
from ember_data import champions as champion_data
from ember_data import config
from ember_data.patches import compute_meta_pulse, latest_patch
from ember_data.pools import (
    compute_fearless_effect,
    compute_head_to_head,
    compute_player_pools,
    compute_team_tendencies,
    find_latest_series,
)
from ember_model.backtest import mask_proba
from ember_model.notes import build_bans_against, build_player_histories, burn_note, pattern_note
from ember_model.propensity import EmberPropensityModel, build_champion_index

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
        roles = {pid: p.get("role", "unknown") for pid, p in pickle.load(f).items()}
    # Pools are cheap (~15 ms), so recompute them: caches built by an older version
    # would otherwise serve pools without the newer fields.
    _store["pools"] = compute_player_pools(_store["rosters"], _store["games"])
    for pid, pool in _store["pools"].items():
        pool["role"] = roles.get(pid, "unknown")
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

    patch_weight_path = cache_dir / config.PATCH_WEIGHT_PICKLE
    if patch_weight_path.exists():
        with open(patch_weight_path, "rb") as f:
            _store["patch_weight"] = pickle.load(f)


def _load_synthetic_data() -> None:
    """Load synthetic demo data."""
    from ember_data.synthetic import generate_synthetic_data

    data = generate_synthetic_data()
    _store["source"] = "synthetic"
    _store.update(data)


def _prepare_model() -> None:
    """Derive what every screen needs: champion keys, current lineups, fitted model."""
    rosters, games, pools = _store["rosters"], _store["games"], _store["pools"]
    champion_index = build_champion_index(rosters, games)
    _store["champion_index"] = champion_index

    # Cover picks, bans (some champions are only ever banned) and the rest of the catalog
    catalog = champion_data.load_champion_catalog()
    _store["champion_catalog"] = catalog
    names = set(champion_index) | {d["champion"] for d in _store["drafts"]} | set(catalog["champions"])
    _store["champion_names"] = sorted(names - {""})
    mapping, _unmapped = champion_data.build_grid_to_ddragon_map(names - {""})
    _store["grid_to_ddragon"] = mapping

    _store["latest_series"] = {}
    for team in _store["teams"]:
        tid = team["team_id"]
        latest = find_latest_series(rosters, games, tid)
        if latest is None:
            continue
        # Drop players who have since moved to another team
        latest["lineup"] = [pid for pid in latest["lineup"] if pools[pid]["team_id"] == tid]
        _store["latest_series"][tid] = latest
        lineup_champions = {
            pid: {c["champion"]: c["games"] for c in pools[pid]["champions"]} for pid in latest["lineup"]
        }
        for pid, role in champion_data.resolve_lineup_roles(lineup_champions).items():
            pools[pid]["role"] = role

    tuning = _store.get("tuning", {})
    model = EmberPropensityModel(
        half_life=tuning.get("best_half_life", config.DEFAULT_HALF_LIFE_DAYS),
        alpha=tuning.get("best_alpha", config.DEFAULT_DIRICHLET_ALPHA),
    )
    player_roles = {pid: p.get("role", "unknown") for pid, p in pools.items()}
    _store["model"] = model.fit(rosters, games, player_roles, champion_index=champion_index)
    _store["histories"] = build_player_histories(rosters, games)
    _store["meta_pulse"] = compute_meta_pulse(_store["drafts"], games)
    _store["bans_against"] = build_bans_against(_store["drafts"], games)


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
    _prepare_model()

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

router = APIRouter(prefix="/api")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _find_team(team_id: str) -> dict | None:
    for t in _store["teams"]:
        if t["team_id"] == team_id:
            return t
    return None


def _simulation_lineup(team_id: str) -> list[tuple[str, str]]:
    """The team's current five as (player_id, role); else any five players with a known role."""
    pools = _store["pools"]
    lineup = _store["latest_series"].get(team_id, {}).get("lineup", [])
    if len(lineup) == 5:
        return [(pid, pools[pid]["role"]) for pid in lineup]
    return [
        (pid, p["role"]) for pid, p in pools.items()
        if p["team_id"] == team_id and p.get("role", "unknown") != "unknown"
    ][:5]


def _end_of_day(date_to: str | None) -> str | None:
    """Make a bare ``YYYY-MM-DD`` upper bound include that whole day."""
    if date_to and len(date_to) == len("YYYY-MM-DD"):
        return f"{date_to}T23:59:59.999Z"
    return date_to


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
        # Recompute from raw data with date filter. Whole careers are kept, as in the
        # unfiltered pools: a player belongs to their latest team inside the window.
        pools = compute_player_pools(_store["rosters"], _store["games"], date_from=date_from, date_to=date_to)
        # Merge in roles from pre-computed pools
        precomputed = _store.get("pools", {})
        for pid, pool in pools.items():
            if pid in precomputed:
                pool["role"] = precomputed[pid].get("role", "unknown")
        return [p for p in pools.values() if p["team_id"] in tids]

    # Use pre-computed pools
    precomputed = _store.get("pools", {})
    return [p for p in precomputed.values() if p["team_id"] in tids]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/teams", response_model=TeamsResponse)
def get_teams():
    """List teams that have at least one player to scout."""
    rostered = {p["team_id"] for p in _store["pools"].values()}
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
        if t["team_id"] in rostered
    ]
    return TeamsResponse(teams=teams, count=len(teams))


@router.get("/teams/{team_id}/pools", response_model=PoolsResponse)
def get_team_pools(
    team_id: str,
    date_from: str | None = Query(None, description="ISO date lower bound (inclusive)"),
    date_to: str | None = Query(None, description="ISO date upper bound (inclusive)"),
):
    """Get champion pools for all players of a team."""
    team = _find_team(team_id)
    if not team:
        raise HTTPException(404, f"Team {team_id} not found")

    # An empty list is a valid answer: the team has no games in this window.
    pools = _filter_pools_for_team(team_id, date_from=date_from, date_to=_end_of_day(date_to))
    lineup = set(_store["latest_series"].get(team_id, {}).get("lineup", []))
    role_order = {role: i for i, role in enumerate(config.ROLES)}

    players = [
        PlayerPool(
            player_id=p["player_id"],
            player_name=p["player_name"].strip(),
            team_id=p["team_id"],
            team_name=p["team_name"],
            role=p.get("role", "unknown"),
            in_lineup=p["player_id"] in lineup,
            total_games=p["total_games"],
            unique_champions=p["unique_champions"],
            comfort_count=p["comfort_count"],
            champions=[ChampionStat(**c) for c in p["champions"]],
        )
        for p in sorted(
            pools,
            key=lambda x: (
                x["player_id"] not in lineup,
                role_order.get(x.get("role", "unknown"), len(role_order)),
                -x["total_games"],
            ),
        )
    ]

    total = sum(p.total_games for p in players)
    return PoolsResponse(
        team_id=team_id,
        team_name=team["name"],
        players=players,
        total_team_games=total,
    )


@router.get("/teams/{team_id}/predictions", response_model=PredictionsResponse)
def get_team_predictions(
    team_id: str,
    burned: Annotated[
        list[str] | None, Query(description="Champions already played in this series, by either team"),
    ] = None,
    top_k: Annotated[int, Query(ge=1, le=20)] = 5,
):
    """Most likely next-game picks per player, never proposing a burned champion."""
    if not _find_team(team_id):
        raise HTTPException(404, f"Team {team_id} not found")

    burned = sorted(set(burned or []))
    model: EmberPropensityModel = _store["model"]
    index_of = {c: i for i, c in enumerate(_store["champion_index"])}
    unknown = [c for c in burned if c not in _store["champion_names"]]
    if unknown:
        raise HTTPException(422, f"Unknown champions: {', '.join(unknown)}")
    burned_idx = {index_of[c] for c in burned if c in index_of}  # the rest were never picked

    latest = _store["latest_series"].get(team_id)
    players = []
    for pool in _filter_pools_for_team(team_id):
        pid = pool["player_id"]
        base = model.predict_proba(pid)
        proba = mask_proba(base, burned_idx)
        top = proba.argsort()[::-1][:top_k]
        note = burn_note(model.champion_index, base, proba, burned_idx) or pattern_note(
            _store["histories"].get(pid, []),
            [model.champion_index[i] for i in top],
            set(burned),
            _store["bans_against"].get(team_id, []),
            _store["meta_pulse"],
        )
        players.append(PlayerPrediction(
            player_id=pid,
            total_games=pool["total_games"],
            effective_games=round(model.effective_games(pid), 1),
            predictions=[
                ChampionPrediction(champion=model.champion_index[i], probability=float(proba[i]))
                for i in top if proba[i] > 0
            ],
            last_series_picks=[RecentPick(**p) for p in latest["picks"].get(pid, [])] if latest else [],
            note=note[0] if note else None,
            note_detail=note[1] if note else None,
        ))

    return PredictionsResponse(
        team_id=team_id,
        mode="series_aware",
        burned=burned,
        half_life_days=model.half_life,
        alpha=model.alpha,
        latest_series=LatestSeries(
            date=latest["date"], opponent_name=latest["opponent_name"], games=latest["games"],
        ) if latest else None,
        players=players,
    )


@router.get("/teams/{team_id}/draft-tendencies", response_model=DraftTendencies)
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
            date_from=date_from, date_to=_end_of_day(date_to),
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


@router.get("/head-to-head", response_model=HeadToHead)
def get_head_to_head(
    team_a: str,
    team_b: str,
    date_from: str | None = Query(None, description="ISO date lower bound (inclusive)"),
    date_to: str | None = Query(None, description="ISO date upper bound (inclusive)"),
):
    """Every series between two teams. No meetings is a valid, empty answer."""
    for tid in (team_a, team_b):
        if not _find_team(tid):
            raise HTTPException(404, f"Team {tid} not found")
    if team_a == team_b:
        raise HTTPException(422, "Choose two different teams")
    return HeadToHead(**compute_head_to_head(
        _store["rosters"], _store["games"], team_a, team_b,
        date_from=date_from, date_to=_end_of_day(date_to),
    ))


@router.get("/meta/fearless-effect", response_model=FearlessEffect)
def get_fearless_effect(
    date_from: str | None = Query(None, description="ISO date lower bound (inclusive)"),
    date_to: str | None = Query(None, description="ISO date upper bound (inclusive)"),
):
    """Get the Fearless effect analysis (meta champion share by game number)."""
    if date_from or date_to:
        fearless = compute_fearless_effect(
            _store["drafts"], _store["games"],
            date_from=date_from, date_to=_end_of_day(date_to),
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


@router.get("/meta/info", response_model=DataInfo)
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
        first_game=min(g["started_at"] for g in games.values()),
        last_game=max(g["started_at"] for g in games.values()),
        latest_patch=latest_patch(games),
    )


@router.get("/meta/pulse", response_model=MetaPulse)
def get_meta_pulse():
    """Champions whose pick rate clearly moved with the current patch."""
    return MetaPulse(**_store["meta_pulse"])


@router.get("/meta/patch-weight", response_model=PatchWeightResult | None)
def get_patch_weight():
    """Whether weighting the current patch more improved the backtest. Null if never run."""
    return _store.get("patch_weight")


@router.get("/meta/model-quality", response_model=ModelQuality)
def get_model_quality():
    """Headline walk-forward accuracy next to the best baseline, both series-aware."""
    bt = _store.get("backtest")
    if not bt:
        return ModelQuality(available=False)
    section = bt["walk_forward"]
    ember = section["results"]["ember__series_aware"]
    baseline = section["results"]["player_most_played__series_aware"]
    return ModelQuality(
        available=True,
        ember_top5=ember["overall"]["top5"],
        ember_top5_ci=list(ember["ci_95"]["top5"]),
        baseline_top5=baseline["overall"]["top5"],
        baseline_top5_ci=list(baseline["ci_95"]["top5"]),
        n=ember["overall"]["n"],
        series=section["total_series"],
        start_date=section["start_date"],
    )


# ---------------------------------------------------------------------------
# Phase 2 endpoints
# ---------------------------------------------------------------------------

@router.post("/simulate", response_model=SimulateResponse)
def simulate_series_endpoint(req: SimulateRequest):
    """Run a Monte Carlo series simulation between two teams."""
    from ember_model.propensity import BanModel
    from ember_model.series_sim import simulate_series

    blue_team = _find_team(req.blue_team_id)
    red_team = _find_team(req.red_team_id)
    if not blue_team:
        raise HTTPException(404, f"Blue team {req.blue_team_id} not found")
    if not red_team:
        raise HTTPException(404, f"Red team {req.red_team_id} not found")

    blue_players = _simulation_lineup(req.blue_team_id)
    red_players = _simulation_lineup(req.red_team_id)
    if len(blue_players) < 5 or len(red_players) < 5:
        raise HTTPException(400, "Both teams need at least 5 players with known roles")

    champion_index = _store["champion_index"]
    grid_to_ddragon = _store["grid_to_ddragon"]
    model = _store["model"]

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


@router.get("/backtest", response_model=BacktestResponse)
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


@router.get("/champions", response_model=ChampionsResponse)
def get_champions():
    """Champion name -> Data Dragon key and class tags. Clients must not derive keys from names."""
    catalog = _store["champion_catalog"]
    return ChampionsResponse(
        version=catalog["version"],
        champions=[
            ChampionMapping(name=name, ddragon_key=key, tags=catalog["tags"].get(key, []))
            for name in _store["champion_names"]
            for key in [_store["grid_to_ddragon"].get(name)]
        ],
    )


# Register router
app.include_router(router)
