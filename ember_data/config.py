"""Paths, constants, and environment resolution."""

from __future__ import annotations

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Data directory (GRID starter repo)
# ---------------------------------------------------------------------------
STL_DATA_DIR: Path = Path(os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter"))

# ---------------------------------------------------------------------------
# Cache directory — derived / computed artefacts, never committed
# ---------------------------------------------------------------------------
CACHE_DIR: Path = Path(os.environ.get("EMBER_CACHE_DIR", Path.home() / ".ember_cache"))

# ---------------------------------------------------------------------------
# Title filter — we only handle League of Legends
# ---------------------------------------------------------------------------
LOL_TITLE = "lol"

# ---------------------------------------------------------------------------
# Draft constants (Fearless 10-ban, 10-pick format)
# ---------------------------------------------------------------------------
ACTIONS_PER_DRAFT = 20  # 10 bans + 10 picks for a complete draft

# Official tournament draft order (for reference / simulator):
# Phase 1 bans:  B1 R1 B2 R2 B3 R3
# Phase 1 picks: B1 / R1 R2 / B2 B3 / R3
# Phase 2 bans:  R4 B4 R5 B5
# Phase 2 picks: R4 / B4 B5 / R5
DRAFT_SEQUENCE_LENGTH = 20

# ---------------------------------------------------------------------------
# Cache file names
# ---------------------------------------------------------------------------
DRAFTS_PARQUET = "drafts.parquet"
GAMES_PARQUET = "games.parquet"
ROSTERS_PARQUET = "rosters.parquet"
TEAMS_PARQUET = "teams.parquet"
PLAYERS_PARQUET = "players.parquet"
CHARACTERS_PARQUET = "characters.parquet"
POOLS_PICKLE = "pools.pkl"
TENDENCIES_PICKLE = "tendencies.pkl"
FEARLESS_PICKLE = "fearless_effect.pkl"
FINGERPRINT_FILE = "fingerprint.json"
CHAMPION_MAP_JSON = "champion_map.json"

# Phase 2 — model artefacts
PROPENSITY_PICKLE = "propensity_model.pkl"
BACKTEST_PICKLE = "backtest_results.pkl"
TUNING_PICKLE = "tuning_results.pkl"
PATCH_WEIGHT_PICKLE = "patch_weight.pkl"

# ---------------------------------------------------------------------------
# Model defaults
# ---------------------------------------------------------------------------
# Chosen by `python -m ember_model --tune` on games before Mar 1, 2026. The published accuracy uses them
DEFAULT_HALF_LIFE_DAYS = 30
DEFAULT_DIRICHLET_ALPHA = 20.0
TRAIN_TEST_SPLIT_DATE = "2026-03-01T00:00:00Z"

# Roles (canonical order)
ROLES = ["top", "jungle", "mid", "bot", "support"]


def ensure_cache_dir() -> Path:
    """Create the cache directory if it doesn't exist and return it."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR
