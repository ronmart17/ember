"""CSV / zst readers and meta-data loading for GRID LoL data."""

from __future__ import annotations

import csv
import hashlib
import json
from collections.abc import Iterator
from pathlib import Path

import zstandard

from ember_data.config import LOL_TITLE, STL_DATA_DIR

# ---------------------------------------------------------------------------
# Low-level readers
# ---------------------------------------------------------------------------

def read_zst_lines(path: Path) -> Iterator[dict]:
    """Stream JSON Lines from a zstd-compressed file, yielding parsed envelopes."""
    with zstandard.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            yield json.loads(line)


# ---------------------------------------------------------------------------
# Meta CSV loaders — filtered to LoL + session_valid where applicable
# ---------------------------------------------------------------------------

def _csv_rows(filename: str, data_dir: Path | None = None) -> list[dict[str, str]]:
    """Read a meta CSV and return all rows as dicts."""
    root = data_dir or STL_DATA_DIR
    with open(root / "meta" / filename, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def load_games(data_dir: Path | None = None) -> dict[str, dict]:
    """Load meta/games.csv → {game_id: row} for valid LoL games."""
    return {
        g["game_id"]: g
        for g in _csv_rows("games.csv", data_dir)
        if g["title"] == LOL_TITLE and g["session_valid"] == "True"
    }


def load_rosters(data_dir: Path | None = None, valid_game_ids: set[str] | None = None) -> list[dict]:
    """Load meta/rosters.csv filtered to LoL.  Optionally restrict to valid game IDs."""
    rows = [r for r in _csv_rows("rosters.csv", data_dir) if r["title"] == LOL_TITLE]
    if valid_game_ids is not None:
        rows = [r for r in rows if r["game_id"] in valid_game_ids]
    return rows


def load_teams(data_dir: Path | None = None) -> list[dict]:
    return [t for t in _csv_rows("teams.csv", data_dir) if t["title"] == LOL_TITLE]


def load_players(data_dir: Path | None = None) -> list[dict]:
    return [p for p in _csv_rows("players.csv", data_dir) if p["title"] == LOL_TITLE]


def load_characters(data_dir: Path | None = None) -> list[dict]:
    return [c for c in _csv_rows("characters.csv", data_dir) if c["title"] == LOL_TITLE]


def load_series_index(data_dir: Path | None = None) -> list[dict]:
    """Load lol/series.csv."""
    root = data_dir or STL_DATA_DIR
    with open(root / "lol" / "series.csv", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


# ---------------------------------------------------------------------------
# Fingerprinting — detect when source data changes
# ---------------------------------------------------------------------------

_FINGERPRINT_FILES = [
    "meta/games.csv",
    "meta/rosters.csv",
    "meta/teams.csv",
    "meta/players.csv",
    "meta/characters.csv",
    "lol/series.csv",
]


def compute_data_fingerprint(data_dir: Path | None = None) -> str:
    """SHA-256 hash of the concatenated sizes+mtimes of key data files."""
    root = data_dir or STL_DATA_DIR
    h = hashlib.sha256()
    for rel in _FINGERPRINT_FILES:
        p = root / rel
        if p.exists():
            stat = p.stat()
            h.update(f"{rel}:{stat.st_size}:{stat.st_mtime_ns}\n".encode())
    return h.hexdigest()
