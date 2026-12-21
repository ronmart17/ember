"""Draft extraction from GRID LoL event feeds.

Implements the draft-order gotcha from CLAUDE.md §3:
- team-picked-character / team-banned-character events arrive BEFORE series-started-game.
- Game ID comes from seriesState.games[-1].id
- Sequence number from draftActions[-1].sequenceNumber
- Drop games rolled back by series-!started-game
- Deduplicate by (game_id, sequenceNumber, champion)
- Keep only games with session_valid == True in meta/games.csv
"""

from __future__ import annotations

import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from ember_data.config import ACTIONS_PER_DRAFT
from ember_data.loader import read_zst_lines

logger = logging.getLogger(__name__)

# Event types we care about for draft extraction
_DRAFT_KEYS = ("team-picked-character", "team-banned-character", "series-started-game", "series-!started-game")


def parse_series_drafts(path: str | Path) -> list[dict]:
    """Extract draft actions from a single series feed file.

    Returns a list of dicts with keys:
        series_id, game_id, seq, action ("pick"/"ban"),
        team_id, team_name, champion_id, champion
    """
    path = Path(path)
    rows: list[dict] = []
    rolled_back: set[str] = set()
    seen: set[tuple[str, int | None, str]] = set()

    for env in read_zst_lines(path):
        # Fast pre-filter: skip lines without draft-related events
        for e in env["events"]:
            t = e["type"]
            if t not in _DRAFT_KEYS:
                continue

            if t == "series-!started-game":
                rolled_back.add(e["target"]["id"])
                continue

            if t not in _DRAFT_KEYS[:2]:
                continue

            # Draft-order gotcha: get game_id from the partial seriesState
            games = (e.get("seriesState") or {}).get("games") or []
            if not games:
                continue
            g = games[-1]
            game_id = g["id"]

            # Sequence number from draftActions
            acts = g.get("draftActions") or []
            seq = acts[-1].get("sequenceNumber") if acts else None

            # Champion info
            target_state = e.get("target", {}).get("state", {})
            champion = target_state.get("name")
            champion_id = e["target"].get("id", "")

            # Deduplicate by (game_id, seq, champion_id)
            key = (game_id, seq, champion_id)
            if key in seen:
                continue
            seen.add(key)

            rows.append({
                "series_id": env["seriesId"],
                "game_id": game_id,
                "seq": seq,
                "action": "pick" if "picked" in t else "ban",
                "team_id": e["actor"]["id"],
                "team_name": e["actor"]["state"].get("name", ""),
                "champion_id": champion_id,
                "champion": champion,
            })

    # Drop rolled-back games
    return [r for r in rows if r["game_id"] not in rolled_back]


def extract_all_drafts(
    data_dir: Path,
    valid_game_ids: set[str],
    *,
    max_workers: int | None = None,
) -> list[dict]:
    """Extract drafts from all LoL series in the data directory.

    Args:
        data_dir: Path to the GRID starter repo root.
        valid_game_ids: Set of game IDs from meta/games.csv with session_valid == True.
        max_workers: Max parallel workers (None = ProcessPoolExecutor default).

    Returns:
        List of draft action dicts, filtered to valid games, sorted by (series_id, game_id, seq).
    """
    import csv

    series_csv = data_dir / "lol" / "series.csv"
    with open(series_csv, encoding="utf-8", newline="") as fh:
        files = [str(data_dir / r["file"]) for r in csv.DictReader(fh)]

    all_rows: list[dict] = []
    incomplete_count = 0

    with ProcessPoolExecutor(max_workers=max_workers) as ex:
        for rows in ex.map(parse_series_drafts, files, chunksize=8):
            # Filter to valid games only
            rows = [r for r in rows if r["game_id"] in valid_game_ids]
            all_rows.extend(rows)

    # Sort by series_id, game_id, seq
    all_rows.sort(key=lambda r: (r["series_id"], r["game_id"], r["seq"] or 0))

    # Count and log incomplete drafts
    from collections import Counter
    game_action_counts = Counter(r["game_id"] for r in all_rows)
    for _game_id, count in game_action_counts.items():
        if count != ACTIONS_PER_DRAFT:
            incomplete_count += 1
    complete = len(game_action_counts) - incomplete_count

    logger.info(
        "Extracted %d draft actions across %d games (%d complete, %d incomplete)",
        len(all_rows), len(game_action_counts), complete, incomplete_count,
    )

    return all_rows
