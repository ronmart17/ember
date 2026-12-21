"""Backtest: time-split evaluation with baselines.

Two evaluation modes:
1. Holdout: train on data before TRAIN_TEST_SPLIT_DATE, test on data after.
2. Walk-forward: for each series from 2025-07-01 onward, fit on all data
   strictly before that series' start date, predict it. Refit every 2 weeks.

Metrics per player-game:
- Top-1/3/5 pick hit rate
- Ban top-5 hit rate (per team-game)
- Log-loss
- Calibration (10 bins)

Compare against baselines: global popularity, player most-played.
Report 95% bootstrap CIs (by series) and sample sizes.
Results split by game number (G1..G5).
"""

from __future__ import annotations

import logging
import math
import time
from collections import defaultdict
from datetime import datetime
from typing import Any

import numpy as np

from ember_data.config import TRAIN_TEST_SPLIT_DATE
from ember_model.propensity import (
    EmberPropensityModel,
    GlobalPopularityBaseline,
    PlayerMostPlayedBaseline,
    build_champion_index,
)

logger = logging.getLogger(__name__)

WALK_FORWARD_START = "2025-07-01T00:00:00Z"
REFIT_INTERVAL_DAYS = 14
N_BOOTSTRAP = 1000
CI_LEVEL = 0.95


# ---------------------------------------------------------------------------
# Core metric computation
# ---------------------------------------------------------------------------

def _evaluate_model(
    model,
    test_rosters: list[dict],
    games: dict[str, dict],
    drafts: list[dict],
) -> list[dict]:
    """Evaluate a model on test data. Returns per-player-game result rows."""
    champ_to_idx = {c: i for i, c in enumerate(model.champion_index)}
    results = []

    for r in test_rosters:
        gid = r["game_id"]
        if gid not in games:
            continue
        pid = r["player_id"]
        champ = r["character_name"]
        cidx = champ_to_idx.get(champ)
        if cidx is None:
            continue

        proba = model.predict_proba(pid)
        p_actual = max(float(proba[cidx]), 1e-10)
        ranked = np.argsort(proba)[::-1]

        rank = int(np.where(ranked == cidx)[0][0]) + 1 if cidx in ranked else len(proba)

        game = games[gid]
        results.append({
            "series_id": game.get("series_id", r.get("series_id", "")),
            "game_id": gid,
            "game_number": int(game.get("game_number", 0)),
            "player_id": pid,
            "champion": champ,
            "rank": rank,
            "p_actual": p_actual,
            "log_loss": -math.log(p_actual),
            "top1": int(rank == 1),
            "top3": int(rank <= 3),
            "top5": int(rank <= 5),
        })

    return results


def _evaluate_bans(
    model,
    test_drafts: list[dict],
    games: dict[str, dict],
) -> list[dict]:
    """Evaluate ban predictions: was each actual ban in the model's top-5 bans?"""
    champ_to_idx = {c: i for i, c in enumerate(model.champion_index)}
    results = []

    # Group bans by game
    bans_by_game: dict[str, list[dict]] = defaultdict(list)
    for d in test_drafts:
        if d["action"] == "ban" and d["game_id"] in games:
            bans_by_game[d["game_id"]].append(d)

    for gid, game_bans in bans_by_game.items():
        game = games[gid]
        for d in game_bans:
            # For ban evaluation, we use the banning team's perspective
            pid_placeholder = d["team_id"]  # use team_id as the "player"
            proba = model.predict_proba(pid_placeholder)
            ranked = np.argsort(proba)[::-1]

            cidx = champ_to_idx.get(d["champion"])
            if cidx is None:
                continue

            rank = int(np.where(ranked == cidx)[0][0]) + 1 if cidx in ranked else len(proba)
            results.append({
                "series_id": game.get("series_id", ""),
                "game_id": gid,
                "game_number": int(game.get("game_number", 0)),
                "team_id": d["team_id"],
                "champion": d["champion"],
                "rank": rank,
                "top5": int(rank <= 5),
            })

    return results


def _aggregate_metrics(results: list[dict]) -> dict[str, Any]:
    """Aggregate per-row results into summary metrics."""
    if not results:
        return {"n": 0, "top1": 0.0, "top3": 0.0, "top5": 0.0, "log_loss": 0.0}

    n = len(results)
    return {
        "n": n,
        "top1": round(sum(r["top1"] for r in results) / n, 4),
        "top3": round(sum(r["top3"] for r in results) / n, 4),
        "top5": round(sum(r["top5"] for r in results) / n, 4),
        "log_loss": round(sum(r["log_loss"] for r in results) / n, 4),
    }


def _aggregate_by_game_number(results: list[dict]) -> dict[int, dict[str, Any]]:
    """Split metrics by game number in the series."""
    by_gn: dict[int, list[dict]] = defaultdict(list)
    for r in results:
        by_gn[r["game_number"]].append(r)
    return {gn: _aggregate_metrics(rows) for gn, rows in sorted(by_gn.items())}


def _bootstrap_ci(
    results: list[dict],
    metric: str,
    rng: np.random.Generator,
    n_boot: int = N_BOOTSTRAP,
) -> tuple[float, float]:
    """Bootstrap 95% CI for a metric, resampling by series."""
    if not results:
        return (0.0, 0.0)

    # Group by series
    by_series: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        by_series[r["series_id"]].append(r)

    series_keys = list(by_series.keys())
    n_series = len(series_keys)
    if n_series < 2:
        val = sum(r[metric] for r in results) / len(results)
        return (round(val, 4), round(val, 4))

    boot_vals = []
    for _ in range(n_boot):
        sampled_keys = rng.choice(series_keys, size=n_series, replace=True)
        sampled = []
        for k in sampled_keys:
            sampled.extend(by_series[k])
        if sampled:
            boot_vals.append(sum(r[metric] for r in sampled) / len(sampled))

    alpha = (1 - CI_LEVEL) / 2
    lo = round(float(np.percentile(boot_vals, alpha * 100)), 4)
    hi = round(float(np.percentile(boot_vals, (1 - alpha) * 100)), 4)
    return (lo, hi)


def _calibration(results: list[dict], n_bins: int = 10) -> list[dict]:
    """Compute calibration: group by predicted probability bin, compare to hit rate."""
    if not results:
        return []

    bins: list[list[dict]] = [[] for _ in range(n_bins)]
    for r in results:
        b = min(int(r["p_actual"] * n_bins), n_bins - 1)
        bins[b].append(r)

    cal = []
    for i, b_rows in enumerate(bins):
        if not b_rows:
            continue
        mean_pred = sum(r["p_actual"] for r in b_rows) / len(b_rows)
        actual_hit = sum(r["top1"] for r in b_rows) / len(b_rows)
        cal.append({
            "bin": i,
            "bin_range": f"{i/n_bins:.1f}-{(i+1)/n_bins:.1f}",
            "mean_predicted": round(mean_pred, 4),
            "actual_hit_rate": round(actual_hit, 4),
            "count": len(b_rows),
        })
    return cal


# ---------------------------------------------------------------------------
# Holdout backtest
# ---------------------------------------------------------------------------

def run_holdout_backtest(
    rosters: list[dict],
    games: dict[str, dict],
    drafts: list[dict],
    player_roles: dict[str, str],
    *,
    split_date: str = TRAIN_TEST_SPLIT_DATE,
    half_life: float = 90,
    alpha: float = 5.0,
    seed: int = 42,
) -> dict[str, Any]:
    """Run holdout backtest: train < split_date, test >= split_date."""
    t0 = time.perf_counter()
    rng = np.random.default_rng(seed)

    champion_index = build_champion_index(rosters, games)

    # Split rosters and drafts
    train_rosters = [
        r for r in rosters
        if r["game_id"] in games and games[r["game_id"]].get("started_at", "") < split_date
    ]
    test_rosters = [
        r for r in rosters
        if r["game_id"] in games and games[r["game_id"]].get("started_at", "") >= split_date
    ]

    # Fit models
    ember = EmberPropensityModel(half_life=half_life, alpha=alpha)
    ember.fit(train_rosters, games, player_roles, champion_index=champion_index, cutoff_date=split_date)

    popularity = GlobalPopularityBaseline()
    popularity.fit(train_rosters, games, champion_index=champion_index, cutoff_date=split_date)

    most_played = PlayerMostPlayedBaseline()
    most_played.fit(train_rosters, games, champion_index=champion_index, cutoff_date=split_date)

    # Evaluate
    models = {"ember": ember, "global_popularity": popularity, "player_most_played": most_played}
    all_results: dict[str, dict[str, Any]] = {}

    for name, model in models.items():
        pick_results = _evaluate_model(model, test_rosters, games, drafts)

        metrics = _aggregate_metrics(pick_results)
        by_gn = _aggregate_by_game_number(pick_results)
        calibration = _calibration(pick_results)

        # Bootstrap CIs
        ci_top1 = _bootstrap_ci(pick_results, "top1", rng)
        ci_top3 = _bootstrap_ci(pick_results, "top3", rng)
        ci_top5 = _bootstrap_ci(pick_results, "top5", rng)
        ci_ll = _bootstrap_ci(pick_results, "log_loss", rng)

        all_results[name] = {
            "overall": metrics,
            "by_game_number": by_gn,
            "calibration": calibration,
            "ci_95": {
                "top1": ci_top1,
                "top3": ci_top3,
                "top5": ci_top5,
                "log_loss": ci_ll,
            },
        }

    elapsed = time.perf_counter() - t0
    n_train = len({r["game_id"] for r in train_rosters})
    n_test = len({r["game_id"] for r in test_rosters})

    return {
        "type": "holdout",
        "split_date": split_date,
        "train_games": n_train,
        "test_games": n_test,
        "test_player_games": len(test_rosters),
        "results": all_results,
        "elapsed_s": round(elapsed, 1),
        "params": {"half_life": half_life, "alpha": alpha},
    }


# ---------------------------------------------------------------------------
# Walk-forward backtest
# ---------------------------------------------------------------------------

def run_walk_forward_backtest(
    rosters: list[dict],
    games: dict[str, dict],
    drafts: list[dict],
    player_roles: dict[str, str],
    *,
    start_date: str = WALK_FORWARD_START,
    refit_days: int = REFIT_INTERVAL_DAYS,
    half_life: float = 90,
    alpha: float = 5.0,
    seed: int = 42,
) -> dict[str, Any]:
    """Walk-forward evaluation: for each series from start_date onward,
    fit on all data strictly before that series' start, predict it.
    Refit every refit_days to keep it fast.
    """
    t0 = time.perf_counter()
    rng = np.random.default_rng(seed)

    champion_index = build_champion_index(rosters, games)

    # Get all series with their start dates (from start_date onward)
    series_dates: dict[str, str] = {}
    for _gid, g in games.items():
        sid = g.get("series_id", "")
        started = g.get("started_at", "")
        if started >= start_date and (sid not in series_dates or started < series_dates[sid]):
            series_dates[sid] = started

    # Sort series by date
    sorted_series = sorted(series_dates.items(), key=lambda x: x[1])
    if not sorted_series:
        return {"type": "walk_forward", "error": "No series after start_date"}

    # Refit schedule: cluster series into refit windows
    refit_windows: list[list[tuple[str, str]]] = []
    current_window: list[tuple[str, str]] = []
    window_start_date = sorted_series[0][1]

    for sid, sdate in sorted_series:
        dt = _parse_iso(sdate)
        ws = _parse_iso(window_start_date)
        if (dt - ws).days >= refit_days and current_window:
            refit_windows.append(current_window)
            current_window = []
            window_start_date = sdate
        current_window.append((sid, sdate))
    if current_window:
        refit_windows.append(current_window)

    # Evaluate each window
    all_pick_results: dict[str, list[dict]] = {"ember": [], "global_popularity": [], "player_most_played": []}
    total_refits = 0

    for window in refit_windows:
        cutoff = window[0][1]  # earliest series date in this window

        # Fit models on data before cutoff
        ember = EmberPropensityModel(half_life=half_life, alpha=alpha)
        ember.fit(rosters, games, player_roles, champion_index=champion_index, cutoff_date=cutoff)

        popularity = GlobalPopularityBaseline()
        popularity.fit(rosters, games, champion_index=champion_index, cutoff_date=cutoff)

        most_played = PlayerMostPlayedBaseline()
        most_played.fit(rosters, games, champion_index=champion_index, cutoff_date=cutoff)

        total_refits += 1

        # Evaluate on all series in this window
        window_sids = {sid for sid, _ in window}
        window_gids = {gid for gid, g in games.items() if g.get("series_id", "") in window_sids}
        window_rosters = [r for r in rosters if r["game_id"] in window_gids]

        for name, model in [("ember", ember), ("global_popularity", popularity), ("player_most_played", most_played)]:
            results = _evaluate_model(model, window_rosters, games, drafts)
            all_pick_results[name].extend(results)

    # Aggregate
    final_results: dict[str, dict[str, Any]] = {}
    for name in all_pick_results:
        pick_results = all_pick_results[name]
        metrics = _aggregate_metrics(pick_results)
        by_gn = _aggregate_by_game_number(pick_results)
        calibration = _calibration(pick_results)
        ci_top1 = _bootstrap_ci(pick_results, "top1", rng)
        ci_top3 = _bootstrap_ci(pick_results, "top3", rng)
        ci_top5 = _bootstrap_ci(pick_results, "top5", rng)
        ci_ll = _bootstrap_ci(pick_results, "log_loss", rng)

        final_results[name] = {
            "overall": metrics,
            "by_game_number": by_gn,
            "calibration": calibration,
            "ci_95": {
                "top1": ci_top1,
                "top3": ci_top3,
                "top5": ci_top5,
                "log_loss": ci_ll,
            },
        }

    elapsed = time.perf_counter() - t0
    total_series = sum(len(w) for w in refit_windows)
    total_pg = sum(len(v) for v in all_pick_results.values()) // 3  # divided by 3 models

    return {
        "type": "walk_forward",
        "start_date": start_date,
        "refit_interval_days": refit_days,
        "total_series": total_series,
        "total_player_games": total_pg,
        "total_refits": total_refits,
        "results": final_results,
        "elapsed_s": round(elapsed, 1),
        "params": {"half_life": half_life, "alpha": alpha},
    }


def _parse_iso(ts: str) -> datetime:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return datetime(2000, 1, 1)


# ---------------------------------------------------------------------------
# Combined backtest runner
# ---------------------------------------------------------------------------

def run_full_backtest(
    rosters: list[dict],
    games: dict[str, dict],
    drafts: list[dict],
    player_roles: dict[str, str],
    *,
    half_life: float = 90,
    alpha: float = 5.0,
    seed: int = 42,
) -> dict[str, Any]:
    """Run both holdout and walk-forward backtests."""
    holdout = run_holdout_backtest(
        rosters, games, drafts, player_roles,
        half_life=half_life, alpha=alpha, seed=seed,
    )
    walk_forward = run_walk_forward_backtest(
        rosters, games, drafts, player_roles,
        half_life=half_life, alpha=alpha, seed=seed,
    )
    return {
        "holdout": holdout,
        "walk_forward": walk_forward,
    }
