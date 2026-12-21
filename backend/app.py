"""FastAPI application for Ember.

Launch:
    uvicorn backend.app:app --reload
    uvicorn backend.app:app --reload  # with EMBER_DEMO=1 for synthetic data
"""

from __future__ import annotations

import logging
import os
import pickle
import time
from contextlib import asynccontextmanager
from typing import Annotated, Any

import numpy as np
import pandas as pd
from fastapi import APIRouter, FastAPI, HTTPException, Query

from backend.models import (
    AfterTuning,
    BacktestResponse,
    BacktestSection,
    BurnForecast,
    CalibrationBin,
    ChampionCount,
    ChampionMapping,
    ChampionPrediction,
    ChampionsResponse,
    ChampionStat,
    CIRange,
    ComfortAtGame,
    DataInfo,
    DraftTendencies,
    FearlessEffect,
    GameNumberShare,
    GamePlan,
    HeadToHead,
    LatestSeries,
    MetaPulse,
    MetricsSummary,
    ModelBacktestResult,
    ModelQuality,
    PatchAdjustment,
    PatchWeightResult,
    PlanItem,
    PlayerPool,
    PlayerPoolHealth,
    PlayerPrediction,
    PoolAtGame,
    PoolsResponse,
    PredictionsResponse,
    RecentPick,
    SimulateRequest,
    SimulateResponse,
    TeamsResponse,
    TeamSummary,
)
from backend.protection import protect
from backend.scrims import our_scrims, scrim_model, scrim_router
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
from ember_data.scrims import Scrim, ScrimLedger, ledger_path
from ember_model.backtest import mask_proba
from ember_model.notes import build_bans_against, build_player_histories, burn_note, pattern_note
from ember_model.patch_changes import adjust, games_seen_on_patch, multiplier
from ember_model.propensity import BanModel, EmberPropensityModel, build_champion_index
from ember_model.recommendations import Recommendation, recommend
from ember_model.scrim_weight import COMFORT_GAMES, comfortable_scrims, scrim_note
from ember_model.series_sim import BLUE, OPPONENT, OUR, RED, Lock, Team, simulate_series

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
            backtest = pickle.load(f)
        if "after_tuning" in backtest["walk_forward"]:
            _store["backtest"] = backtest
        else:
            logger.warning("Backtest results are from an older version. Run `python -m ember_model --backtest`.")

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
    # Cover picks, bans (some champions are only ever banned) and the rest of the catalog
    catalog = champion_data.load_champion_catalog()
    _store["champion_catalog"] = catalog
    names = (set(build_champion_index(rosters, games)) | {d["champion"] for d in _store["drafts"]}) - {""}
    mapping, _unmapped = champion_data.build_grid_to_ddragon_map(names)
    # The catalog may spell a champion differently: one name each, the one in the match data
    unseen = {name: key for name, key in catalog["champions"].items() if key not in mapping.values()}
    _store["grid_to_ddragon"] = mapping | unseen
    # Everyone is in the model, so scrims and what-ifs work on champions nobody has played on stage
    champion_index = sorted(names | set(unseen))
    _store["champion_index"] = champion_index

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
    _store["ban_model"] = BanModel().fit(_store["drafts"], games, champion_index)
    _store["seen_on_patch"] = games_seen_on_patch(_store["drafts"], games, latest_patch(games))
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
    _store["scrims"] = ScrimLedger(ledger_path(demo))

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

protect(app)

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
    scrims: Annotated[bool, Query(description="Count our scrim ledger in. Only for our own team")] = False,
):
    """Most likely next-game picks per player, never proposing a burned champion."""
    if not _find_team(team_id):
        raise HTTPException(404, f"Team {team_id} not found")

    burned = sorted(set(burned or []))
    model: EmberPropensityModel = _store["model"]
    ledger = our_scrims(_store, team_id) if scrims else []
    boosted = scrim_model(_store, ledger)
    index_of = {c: i for i, c in enumerate(_store["champion_index"])}
    unknown = [c for c in burned if c not in _store["champion_index"]]
    if unknown:
        raise HTTPException(422, f"Unknown champions: {', '.join(unknown)}")
    burned_idx = {index_of[c] for c in burned if c in index_of}  # the rest were never picked

    latest = _store["latest_series"].get(team_id)
    lineup = {pid for pid, _ in _simulation_lineup(team_id)}
    players = []
    for pool in _filter_pools_for_team(team_id):
        pid = pool["player_id"]
        base = boosted.predict_proba(pid)
        proba = mask_proba(base, burned_idx)
        official = mask_proba(model.predict_proba(pid), burned_idx)
        top = proba.argsort()[::-1][:top_k]
        played = {c["champion"]: c["games"] for c in pool["champions"]}
        note = burn_note(model.champion_index, base, proba, burned_idx) or scrim_note(
            pid, ledger, played, set(burned),
        ) or pattern_note(
            _store["histories"].get(pid, []),
            [model.champion_index[i] for i in top],
            set(burned),
            _store["bans_against"].get(team_id, []),
            _store["meta_pulse"],
        )
        players.append(PlayerPrediction(
            player_id=pid,
            player_name=pool["player_name"].strip(),
            role=pool["role"],
            in_lineup=pid in lineup,
            total_games=pool["total_games"],
            effective_games=round(boosted.effective_games(pid), 1),
            scrims=sum(s.player_id == pid for s in ledger),
            pool_left=max(0.0, 1.0 - float(base[list(burned_idx)].sum())),
            predictions=[
                ChampionPrediction(
                    champion=model.champion_index[i],
                    probability=float(proba[i]),
                    official_probability=float(official[i]),
                )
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
    """Walk-forward accuracy before a draft starts, next to the best baseline. Both skip burned champions."""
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

def _simulation_team(
    team_id: str, multipliers: dict[int, float], scrims: list[Scrim]
) -> tuple[Team, list[dict], np.ndarray]:
    """A team's current five, top to support, and which comfort picks come only from scrims."""
    pools, model = _store["pools"], _store["model"]
    index_of = {c: i for i, c in enumerate(_store["champion_index"])}
    lineup = sorted(_simulation_lineup(team_id), key=lambda p: config.ROLES.index(p[1]))
    if len({role for _, role in lineup}) < 5:
        raise HTTPException(422, f"{_find_team(team_id)['name']} has no complete lineup in this data")
    games = np.zeros((5, len(index_of)), dtype=int)
    in_scrims = np.zeros_like(games)
    slot_of = {pid: slot for slot, (pid, _) in enumerate(lineup)}
    for pid, slot in slot_of.items():
        for c in pools[pid]["champions"]:
            games[slot, index_of[c["champion"]]] = c["games"]
    for (pid, champion), n in comfortable_scrims(scrims).items():
        if pid in slot_of and champion in index_of:
            in_scrims[slot_of[pid], index_of[champion]] = n
    comfort = games + in_scrims >= COMFORT_GAMES

    def chances(of: EmberPropensityModel) -> np.ndarray:
        return adjust(np.stack([of.predict_proba(pid) for pid, _ in lineup]), multipliers)

    team = Team(
        players=[pid for pid, _ in lineup],
        pick_proba=chances(scrim_model(_store, scrims)),
        comfort=comfort,
        ban_proba={side: _store["ban_model"].predict_ban_proba(team_id, side) for side in (BLUE, RED)},
        known_proba=chances(model),
    )
    return team, [pools[pid] for pid, _ in lineup], comfort & (games < COMFORT_GAMES)


def _resolve_locks(req: SimulateRequest, teams: tuple[Team, Team], burned: set[int]) -> list[Lock]:
    """Turn what-if locks into indices, refusing any series that Fearless would not allow."""
    index_of = {c: i for i, c in enumerate(_store["champion_index"])}
    locks: list[Lock] = []
    for k in req.locks:
        champ = index_of.get(k.champion)
        if champ is None:
            raise HTTPException(422, f"Unknown champion: {k.champion}")
        if champ in burned:
            raise HTTPException(422, f"{k.champion} is already burned")
        if not req.next_game <= k.game <= req.best_of:
            raise HTTPException(422, f"Game {k.game} is not left to play")
        team = OUR if k.team == "our" else OPPONENT
        slot = None
        if k.action == "pick":
            if k.player_id not in teams[team].players:
                raise HTTPException(422, "A locked pick needs a player from that team's lineup")
            slot = teams[team].players.index(k.player_id)
        same_game = [o for o in locks if o.game == k.game]
        if any(o.champion == champ for o in same_game):
            raise HTTPException(422, f"{k.champion} is already locked in game {k.game}")
        picks_of_it = [o for o in locks if o.champion == champ and o.action == "pick"]
        if k.action == "pick" and picks_of_it:
            raise HTTPException(422, f"{k.champion} is already picked in game {picks_of_it[0].game}")
        banned_later = [o for o in locks if o.champion == champ and o.action == "ban" and o.game > k.game]
        picked_before = [o for o in picks_of_it if o.game < k.game]
        if (k.action == "pick" and banned_later) or (k.action == "ban" and picked_before):
            raise HTTPException(422, f"{k.champion} would be burned by then, so it cannot be banned later")
        if slot is not None and any(o.team == team and o.player == slot for o in same_game):
            raise HTTPException(422, f"That player already has a pick locked in game {k.game}")
        if k.action == "ban" and sum(o.team == team and o.action == "ban" for o in same_game) == 5:
            raise HTTPException(422, f"That team already has 5 bans locked in game {k.game}")
        locks.append(Lock(k.game, team, k.action, champ, slot))
    return locks


@router.post("/simulate", response_model=SimulateResponse)
def simulate_series_endpoint(req: SimulateRequest):
    """Simulate the games left in a series and plan what to burn, save and ban in each."""
    t0 = time.perf_counter()
    for tid in (req.our_team_id, req.opponent_team_id):
        if not _find_team(tid):
            raise HTTPException(404, f"Team {tid} not found")
    if req.our_team_id == req.opponent_team_id:
        raise HTTPException(422, "Choose two different teams")
    if req.next_game > req.best_of:
        raise HTTPException(422, "No games left in this series")
    unknown = [c for c in [*req.burned, *(p.champion for p in req.patch_changes)] if c not in _store["champion_index"]]
    if unknown:
        raise HTTPException(422, f"Unknown champions: {', '.join(unknown)}")

    champions = _store["champion_index"]
    index_of = {c: i for i, c in enumerate(champions)}
    seen = _store["seen_on_patch"]
    adjustments = [
        PatchAdjustment(
            champion=p.champion,
            direction=p.direction,
            games_seen=seen.get(p.champion, 0),
            multiplier=multiplier(p.direction, p.strength, seen.get(p.champion, 0)),
        )
        for p in {p.champion: p for p in req.patch_changes}.values()
    ]
    multipliers = {index_of[a.champion]: a.multiplier for a in adjustments if a.champion in index_of}
    ledger = our_scrims(_store, req.our_team_id)
    our, our_pools, only_scrims = _simulation_team(req.our_team_id, multipliers, ledger)
    opponent, their_pools, _ = _simulation_team(req.opponent_team_id, multipliers, [])
    on_stage = [{c["champion"] for c in p["champions"]} for p in our_pools]

    def scrim_label(i: Recommendation) -> str | None:
        if i.type == "ban" or not only_scrims[i.player, i.champion]:
            return None
        return "comfort" if champions[i.champion] in on_stage[i.player] else "hidden"

    burned = {index_of[c] for c in req.burned if c in index_of}
    locks = _resolve_locks(req, (our, opponent), burned)
    games = list(range(req.next_game, req.best_of + 1))
    our_sides = {g: req.our_sides.get(g, BLUE if g % 2 else RED) for g in games}

    sim = simulate_series(
        our, opponent, games=games, our_sides=our_sides, burned=burned, locks=locks, n_sims=req.n_sims, seed=req.seed,
    )
    names = tuple([p["player_name"].strip() for p in side] for side in (our_pools, their_pools))
    items, effect = recommend(
        sim, our, opponent, champions, names, our_sides=our_sides, burned=burned, locks=locks, seed=req.seed,
    )

    health = []
    for which, team, pools in (("our", our, our_pools), ("opponent", opponent, their_pools)):
        left = {g: (sim.pool_left(team, g), sim.comfort_left(team, g)) for g in games}
        health += [
            PlayerPoolHealth(
                player_id=pool["player_id"],
                player_name=pool["player_name"].strip(),
                role=pool["role"],
                team=which,
                comfort_total=int(team.comfort[slot].sum()),
                comfort_from_scrims=int(only_scrims[slot].sum()) if which == "our" else 0,
                games=[
                    PoolAtGame(
                        game=g,
                        pool_left=float(share[:, slot].mean()),
                        comfort_left=float(comfort[:, slot].mean()),
                        at_least_3=float((comfort[:, slot] >= 3).mean()),
                    )
                    for g, (share, comfort) in left.items()
                ],
            )
            for slot, pool in enumerate(pools)
        ]

    # Each champion is picked at most once per series, so these are shares of the series
    before_last = sim.picks[:-1]
    taken = [
        np.bincount(before_last[:, :, side].ravel(), minlength=len(champions)) / req.n_sims for side in (OUR, OPPONENT)
    ]
    either = taken[OUR] + taken[OPPONENT]
    likeliest = [int(c) for c in either.argsort()[::-1][:10] if either[c]]
    pools_of = (our_pools, their_pools)
    return SimulateResponse(
        n_sims=req.n_sims,
        seed=req.seed,
        elapsed_s=round(time.perf_counter() - t0, 3),
        patch=_store["meta_pulse"]["patch"],
        games=[
            GamePlan(
                game=g,
                our_side=our_sides[g],
                items=[
                    PlanItem(
                        type=i.type,
                        champion=champions[i.champion],
                        player_id=pools_of[i.type == "ban"][i.player]["player_id"],
                        player_name=names[i.type == "ban"][i.player],
                        reason=i.reason,
                        detail=i.detail,
                        scrim=scrim_label(i),
                    )
                    for i in items if i.game == g
                ],
            )
            for g in games
        ],
        pool_health=health,
        burned_before_last=[
            BurnForecast(champion=champions[c], by_us=float(taken[OUR][c]), by_them=float(taken[OPPONENT][c]))
            for c in likeliest
        ],
        comfort_with_plan=effect.with_plan,
        comfort_without_plan=effect.without_plan,
        comfort_by_game=[
            ComfortAtGame(game=g, with_plan=w, without_plan=wo) for g, (w, wo) in effect.by_game.items()
        ],
        adjustments=adjustments,
        scrims_used=sum(s.player_id in our.players for s in ledger),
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
            after_tuning=AfterTuning(**data["after_tuning"]) if data.get("after_tuning") else None,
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
            for name in _store["champion_index"]
            for key in [_store["grid_to_ddragon"].get(name)]
        ],
    )


# Register router
app.include_router(router)
app.include_router(scrim_router(_store))
