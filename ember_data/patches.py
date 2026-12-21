"""Patch order and the meta pulse: whose pick rate moved with the current patch.

Uses only the ``patch`` column of the GRID games. Nothing here knows what a patch
changed, only what teams did afterwards.
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

MIN_CURRENT_GAMES = 20
MIN_PREVIOUS_GAMES = 40  # earlier patches are pooled, newest first, until they reach this
MIN_PICKS = 5  # on either side of the comparison
# About 150 champions are compared at once, so the usual 5% would raise false alarms
MAX_CHANCE = 0.01


def patch_key(patch: str) -> tuple[int, ...]:
    """Sort key: 16.9 comes before 16.10."""
    return tuple(int(part) for part in patch.split("."))


def latest_patch(games: dict[str, dict]) -> str:
    return max({g["patch"] for g in games.values()}, key=patch_key)


def _fisher(a: int, n1: int, b: int, n2: int) -> float:
    """Two-sided Fisher exact test for a of n1 against b of n2."""
    k, total = a + b, math.comb(n1 + n2, a + b)

    def chance(x: int) -> float:
        return math.comb(n1, x) * math.comb(n2, k - x) / total

    limit = chance(a) * (1 + 1e-9)
    return min(1.0, sum(p for x in range(max(0, k - n2), min(k, n1) + 1) if (p := chance(x)) <= limit))


def compute_meta_pulse(drafts: list[dict], games: dict[str, dict]) -> dict[str, Any]:
    """Champions picked clearly more or less often on the current patch than just before it.

    ``changes`` is empty, with ``enough_data`` False, when either side has too few games.
    """
    drafted = {d["game_id"] for d in drafts if d["game_id"] in games}
    by_patch: dict[str, set[str]] = defaultdict(set)
    for gid in drafted:
        by_patch[games[gid]["patch"]].add(gid)

    patch = latest_patch(games)
    current = by_patch[patch]
    previous: set[str] = set()
    previous_patches: list[str] = []
    for p in sorted(by_patch.keys() - {patch}, key=patch_key, reverse=True):
        if len(previous) >= MIN_PREVIOUS_GAMES:
            break
        previous |= by_patch[p]
        previous_patches.append(p)

    enough = len(current) >= MIN_CURRENT_GAMES and len(previous) >= MIN_PREVIOUS_GAMES
    changes = []
    if enough:
        now: dict[str, set[str]] = defaultdict(set)
        before: dict[str, set[str]] = defaultdict(set)
        teams: dict[str, set[str]] = defaultdict(set)
        for d in drafts:
            if d["action"] != "pick":
                continue
            if d["game_id"] in current:
                now[d["champion"]].add(d["game_id"])
                teams[d["champion"]].add(d["team_id"])
            elif d["game_id"] in previous:
                before[d["champion"]].add(d["game_id"])
        for champ in now.keys() | before.keys():
            a, b = len(now[champ]), len(before[champ])
            chance = _fisher(a, len(current), b, len(previous))
            if max(a, b) >= MIN_PICKS and chance < MAX_CHANCE:
                changes.append({
                    "champion": champ,
                    "picks": a,
                    "rate": a / len(current),
                    "previous_picks": b,
                    "previous_rate": b / len(previous),
                    "teams": len(teams[champ]),
                    "chance": chance,
                })
        changes.sort(key=lambda c: (c["chance"], c["champion"]))

    return {
        "patch": patch,
        "games": len(current),
        "teams": len({t for gid in current for t in (games[gid]["team1_id"], games[gid]["team2_id"])}),
        "previous_patches": previous_patches[::-1],
        "previous_games": len(previous),
        "enough_data": enough,
        "changes": changes,
    }
