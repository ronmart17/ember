"""Experiment: should games on the current patch weigh more than their age says?

Repeats the walk-forward backtest, multiplying the weight of every earlier game played
on the patch of the series being predicted. The multiplier is chosen on series before
TRAIN_TEST_SPLIT_DATE and has to help on the later series too, which had no say in the
choice. Otherwise it stays out of the model.
"""

from __future__ import annotations

import time
from collections import defaultdict
from typing import Any

import numpy as np

from ember_data.config import ROLES, TRAIN_TEST_SPLIT_DATE
from ember_model.backtest import (
    REFIT_INTERVAL_DAYS,
    WALK_FORWARD_START,
    _build_in_draft_map,
    _build_series_burn_map,
    _find_player_draft_seq,
    _get_in_draft_unavailable,
    _parse_iso,
)
from ember_model.propensity import _parse_ts, build_champion_index

MULTIPLIERS = (1.25, 1.5, 2.0, 3.0, 4.0, 6.0, 10.0)
DECIDING_MODE = "series_aware"  # what the scouting screens show
MODES = ("series_aware", "in_draft")


def run_patch_weight_experiment(
    rosters: list[dict],
    games: dict[str, dict],
    drafts: list[dict],
    player_roles: dict[str, str],
    *,
    half_life: float,
    alpha: float,
    multipliers: tuple[float, ...] = MULTIPLIERS,
    start_date: str = WALK_FORWARD_START,
    split_date: str = TRAIN_TEST_SPLIT_DATE,
    seed: int = 42,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    champions = build_champion_index(rosters, games)
    index = {c: i for i, c in enumerate(champions)}
    rows = [r for r in rosters if r["game_id"] in games and r["character_name"] in index]
    players = sorted({r["player_id"] for r in rows})
    n_champs, n_players = len(champions), len(players)

    player_of = {p: i for i, p in enumerate(players)}
    player = np.array([player_of[r["player_id"]] for r in rows])
    champ = np.array([index[r["character_name"]] for r in rows])
    started = np.array([games[r["game_id"]]["started_at"] for r in rows])
    day = np.array([_parse_ts(s) for s in started])
    patch = np.array([games[r["game_id"]]["patch"] for r in rows])
    series = np.array([games[r["game_id"]]["series_id"] for r in rows])
    unknown = len(ROLES)
    role = np.array([ROLES.index(r) if (r := player_roles.get(p)) in ROLES else unknown for p in players])

    # What each pick could not be, per prediction mode
    burned_before = _build_series_burn_map(rosters, games)
    draft_of = _build_in_draft_map(drafts, games)
    blocked = {mode: np.zeros((len(rows), n_champs), dtype=bool) for mode in MODES}
    for i, r in enumerate(rows):
        burned = burned_before[series[i]][r["game_id"]]
        actions = draft_of.get(r["game_id"], [])
        seq = _find_player_draft_seq(actions, r["player_id"], r["team_id"], r["character_name"])
        drafted = _get_in_draft_unavailable(actions, seq) if seq is not None else set()
        blocked["series_aware"][i, [index[c] for c in burned if c in index]] = True
        blocked["in_draft"][i, [index[c] for c in burned | drafted if c in index]] = True

    rows_of: dict[str, list[int]] = defaultdict(list)
    for i, sid in enumerate(series):
        rows_of[sid].append(i)
    starts = sorted((min(started[ids]), sid) for sid, ids in rows_of.items())
    windows: list[list[tuple[str, str]]] = []
    for start, sid in starts:
        if start < start_date:
            continue
        if not windows or (_parse_iso(start) - _parse_iso(windows[-1][0][0])).days >= REFIT_INTERVAL_DAYS:
            windows.append([])
        windows[-1].append((start, sid))

    def hits(multiplier: float) -> dict[str, np.ndarray]:
        """Whether each pick was in the top 5; NaN for picks outside the evaluation."""
        out = {mode: np.full(len(rows), np.nan) for mode in MODES}
        for window in windows:
            past = started < window[0][0]
            age = np.maximum(0.0, day[past].max() - day[past])
            recency = np.exp(-np.log(2) * age / half_life)
            by_patch: dict[str, list[int]] = defaultdict(list)
            for _, sid in window:
                for i in rows_of[sid]:
                    by_patch[patch[i]].append(i)
            for current, ids in by_patch.items():
                weight = recency * np.where(patch[past] == current, multiplier, 1.0)
                counts = np.bincount(
                    player[past] * n_champs + champ[past], weight, n_players * n_champs
                ).reshape(n_players, n_champs)
                prior = np.full((unknown + 1, n_champs), 1.0 / n_champs)
                for r in range(unknown):
                    total = counts[role == r].sum(axis=0)
                    if total.sum() > 0:
                        prior[r] = total / total.sum()
                score = counts[player[ids]] + alpha * prior[role[player[ids]]]
                for mode in MODES:
                    left = np.where(blocked[mode][ids], 0.0, score)
                    actual = left[np.arange(len(ids)), champ[ids]]
                    out[mode][ids] = (left > actual[:, None]).sum(axis=1) < 5
        return out

    base = hits(1.0)
    tested = ~np.isnan(base[DECIDING_MODE])
    early = tested & (started < split_date)
    late = tested & (started >= split_date)
    rng = np.random.default_rng(seed)

    def compare(mode: str, new: np.ndarray, mask: np.ndarray) -> dict[str, Any]:
        """Change in top-5 on the same picks, with an interval that resamples whole series."""
        diff = new[mask] - base[mode][mask]
        _, group = np.unique(series[mask], return_inverse=True)
        n, total = np.bincount(group), np.bincount(group, diff)
        draw = rng.integers(0, len(n), (1000, len(n)))
        low, high = np.percentile(total[draw].sum(axis=1) / n[draw].sum(axis=1), [2.5, 97.5])
        return {
            "top5": float(new[mask].mean()), "change": float(diff.mean()), "ci": [float(low), float(high)],
            "n": int(mask.sum()),
        }

    trials = []
    for m in multipliers:
        new = hits(m)
        trials.append({
            "multiplier": m,
            "tuning": {mode: compare(mode, new[mode], early) for mode in MODES},
            "check": {mode: compare(mode, new[mode], late) for mode in MODES},
        })
    best = max(trials, key=lambda t: t["tuning"][DECIDING_MODE]["change"])
    return {
        "kept": all(best[part][DECIDING_MODE]["change"] > 0 for part in ("tuning", "check")),
        "best_multiplier": best["multiplier"],
        "split_date": split_date,
        "half_life": half_life,
        "baseline": {
            "tuning": {mode: float(base[mode][early].mean()) for mode in MODES},
            "check": {mode: float(base[mode][late].mean()) for mode in MODES},
        },
        "trials": trials,
        "elapsed_s": round(time.perf_counter() - t0, 1),
    }
