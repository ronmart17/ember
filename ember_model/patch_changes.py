"""Buffs and nerfs marked by the coach. A judgement, not a measurement.

The multipliers are modest guesses. They fade as teams show what they really think of a
champion: after n games on the patch with it picked or banned, k / (n + k) of the
adjustment is left.
"""

from __future__ import annotations

import numpy as np

STRENGTH = {"light": 1.15, "strong": 1.30}
FADE_GAMES = 10


def games_seen_on_patch(drafts: list[dict], games: dict[str, dict], patch: str) -> dict[str, int]:
    """Games on a patch in which each champion was picked or banned."""
    seen: dict[str, set[str]] = {}
    for d in drafts:
        if d["game_id"] in games and games[d["game_id"]]["patch"] == patch:
            seen.setdefault(d["champion"], set()).add(d["game_id"])
    return {champ: len(ids) for champ, ids in seen.items()}


def multiplier(direction: str, strength: str, games_seen: int) -> float:
    full = STRENGTH[strength] if direction == "buff" else 1 / STRENGTH[strength]
    return 1 + (full - 1) * FADE_GAMES / (games_seen + FADE_GAMES)


def adjust(proba: np.ndarray, multipliers: dict[int, float]) -> np.ndarray:
    """Scale some champions and renormalise each player (last axis)."""
    scaled = proba.copy()
    for champ, m in multipliers.items():
        scaled[..., champ] *= m
    return scaled / scaled.sum(axis=-1, keepdims=True)
