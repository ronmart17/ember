"""Cache builder: extracts drafts, computes pools/tendencies, writes parquet/pickle.

Usage:
    python -m ember_data            # build cache from GRID data
    python -m ember_data --force    # rebuild even if fingerprint matches
"""

from __future__ import annotations

import json
import logging
import pickle
import time
from pathlib import Path

import pandas as pd

from ember_data import config
from ember_data.champions import build_grid_to_ddragon_map, infer_player_roles
from ember_data.drafts import extract_all_drafts
from ember_data.loader import (
    compute_data_fingerprint,
    load_characters,
    load_games,
    load_players,
    load_rosters,
    load_teams,
)
from ember_data.pools import compute_fearless_effect, compute_player_pools, compute_team_tendencies

logger = logging.getLogger(__name__)


def _is_cache_valid(data_dir: Path, cache_dir: Path) -> bool:
    """Check if cache fingerprint matches current data."""
    fp_path = cache_dir / config.FINGERPRINT_FILE
    if not fp_path.exists():
        return False
    with open(fp_path, encoding="utf-8") as f:
        stored = json.load(f)
    current = compute_data_fingerprint(data_dir)
    return stored.get("fingerprint") == current


def _write_fingerprint(data_dir: Path, cache_dir: Path) -> None:
    fp = compute_data_fingerprint(data_dir)
    fp_path = cache_dir / config.FINGERPRINT_FILE
    with open(fp_path, "w", encoding="utf-8") as f:
        json.dump({"fingerprint": fp, "data_dir": str(data_dir.resolve())}, f, indent=2)


def build_cache(data_dir: Path | None = None, *, force: bool = False) -> Path:
    """Build all cached artefacts from GRID data.

    Returns the cache directory path.
    """
    data_dir = (data_dir or config.STL_DATA_DIR).resolve()
    cache_dir = config.ensure_cache_dir()

    if not force and _is_cache_valid(data_dir, cache_dir):
        logger.info("Cache is up to date (fingerprint matches). Use --force to rebuild.")
        return cache_dir

    t0 = time.perf_counter()
    logger.info("Building cache from %s -> %s", data_dir, cache_dir)

    # ---- 1. Load meta CSVs ----
    logger.info("Loading meta CSVs...")
    games = load_games(data_dir)
    rosters = load_rosters(data_dir, valid_game_ids=set(games))
    teams = load_teams(data_dir)
    players = load_players(data_dir)
    characters = load_characters(data_dir)

    # Save meta as parquet
    pd.DataFrame(list(games.values())).to_parquet(cache_dir / config.GAMES_PARQUET, index=False)
    pd.DataFrame(rosters).to_parquet(cache_dir / config.ROSTERS_PARQUET, index=False)
    pd.DataFrame(teams).to_parquet(cache_dir / config.TEAMS_PARQUET, index=False)
    pd.DataFrame(players).to_parquet(cache_dir / config.PLAYERS_PARQUET, index=False)
    pd.DataFrame(characters).to_parquet(cache_dir / config.CHARACTERS_PARQUET, index=False)

    # ---- 2. Extract drafts ----
    logger.info("Extracting drafts from event feeds (this takes ~1 min)...")
    drafts = extract_all_drafts(data_dir, set(games))
    pd.DataFrame(drafts).to_parquet(cache_dir / config.DRAFTS_PARQUET, index=False)

    # ---- 3. Champion mapping ----
    logger.info("Building champion name mapping...")
    grid_names = {r["character_name"] for r in rosters}
    grid_to_ddragon, unmapped = build_grid_to_ddragon_map(grid_names)
    if unmapped:
        logger.warning("Unmapped champion names: %s", unmapped)
    else:
        logger.info("All %d champion names mapped successfully.", len(grid_to_ddragon))

    # ---- 4. Infer player roles ----
    logger.info("Inferring player roles...")
    player_roles = infer_player_roles(rosters, games, grid_to_ddragon)

    # ---- 5. Compute pools (all players) ----
    logger.info("Computing player pools...")
    pools = compute_player_pools(rosters, games)
    # Add inferred role to each player's pool
    for pid, pool in pools.items():
        pool["role"] = player_roles.get(pid, "unknown")
    with open(cache_dir / config.POOLS_PICKLE, "wb") as f:
        pickle.dump(pools, f)

    # ---- 6. Compute tendencies per team ----
    logger.info("Computing team tendencies...")
    team_id_sets: dict[str, set[str]] = {}
    for t in teams:
        team_id_sets[t["team_id"]] = {t["team_id"]}
    all_tendencies = {}
    for tid, tids in team_id_sets.items():
        all_tendencies[tid] = compute_team_tendencies(drafts, games, tids)
    with open(cache_dir / config.TENDENCIES_PICKLE, "wb") as f:
        pickle.dump(all_tendencies, f)

    # ---- 7. Fearless effect ----
    logger.info("Computing Fearless effect...")
    fearless = compute_fearless_effect(drafts, games)
    with open(cache_dir / config.FEARLESS_PICKLE, "wb") as f:
        pickle.dump(fearless, f)

    # ---- 8. Write fingerprint ----
    _write_fingerprint(data_dir, cache_dir)

    elapsed = time.perf_counter() - t0
    logger.info("Cache built in %.1f s", elapsed)
    logger.info(
        "Stats: %d valid games, %d rosters, %d draft actions, %d teams, %d players, %d champions",
        len(games), len(rosters), len(drafts), len(teams), len(players), len(characters),
    )

    return cache_dir
