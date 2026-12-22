"""Backtest: time-split evaluation with baselines.

Three prediction modes:
- "naive": raw model probability (no Fearless awareness)
- "series_aware": mask champions picked by either team in earlier games
  of the same series, then renormalise
- "in_draft": additionally mask champions already banned or picked
  earlier in the current game's draft at the moment of each pick

Two evaluation schemes:
1. Holdout: train on data before TRAIN_TEST_SPLIT_DATE, test on data after.
2. Walk-forward: for each series from 2025-07-01 onward, fit on all data
   strictly before that series' start date, predict it. Refit every 2 weeks.

Metrics per player-game:
- Top-1/3/5 pick hit rate
- Log-loss
- Calibration, over every champion offered a chance and not only the one picked

Compare against baselines: global popularity, player most-played.
Report 95% bootstrap CIs (by series) and sample sizes.
Results split by game number (G1..G5).
"""

from __future__ import annotations

import itertools
import logging
import math
import time
from collections import defaultdict
from datetime import datetime
from typing import Any, Literal

import numpy as np

from ember_data.config import DEFAULT_DIRICHLET_ALPHA, DEFAULT_HALF_LIFE_DAYS, TRAIN_TEST_SPLIT_DATE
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
CALIBRATION_EDGES = (0.0, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0)

PredictionMode = Literal["naive", "series_aware", "in_draft"]


# ---------------------------------------------------------------------------
# Fearless masking helpers
# ---------------------------------------------------------------------------

def _build_series_burn_map(
    rosters: list[dict],
    games: dict[str, dict],
) -> dict[str, dict[str, set[str]]]:
    """Build {series_id: {game_id: set of champions picked in EARLIER games}}.

    For each game in a series, the mask is champions picked by EITHER team
    in games with a lower game_number.
    """
    # Group rosters by series
    series_games: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for r in rosters:
        gid = r["game_id"]
        if gid not in games:
            continue
        sid = games[gid].get("series_id", r.get("series_id", ""))
        series_games[sid][gid].append(r)

    result: dict[str, dict[str, set[str]]] = {}
    for sid, game_rosters in series_games.items():
        # Sort games by game_number
        game_order = sorted(
            game_rosters.keys(),
            key=lambda g: int(games[g].get("game_number", 0)),
        )
        burned_so_far: set[str] = set()
        result[sid] = {}
        for gid in game_order:
            result[sid][gid] = set(burned_so_far)  # copy of what's burned BEFORE this game
            # Add this game's picks to burned
            for r in game_rosters[gid]:
                burned_so_far.add(r["character_name"])

    return result


def _build_in_draft_map(
    drafts: list[dict],
    games: dict[str, dict],
) -> dict[str, list[dict]]:
    """Build {game_id: [draft actions sorted by seq]}.

    Each action has: seq, action, team_id, champion.
    """
    by_game: dict[str, list[dict]] = defaultdict(list)
    for d in drafts:
        if d["game_id"] in games:
            by_game[d["game_id"]].append(d)
    # Sort each game's actions by seq
    for gid in by_game:
        by_game[gid].sort(key=lambda x: x.get("seq") or 0)
    return dict(by_game)


def _get_in_draft_unavailable(
    draft_actions: list[dict],
    target_seq: int,
) -> set[str]:
    """Get champions already picked or banned before target_seq in this game's draft."""
    unavail: set[str] = set()
    for d in draft_actions:
        seq = d.get("seq") or 0
        if seq >= target_seq:
            break
        unavail.add(d["champion"])
    return unavail


def _find_player_draft_seq(
    draft_actions: list[dict],
    player_id: str,
    team_id: str,
    champion: str,
) -> int | None:
    """Find the sequence number of a player's pick in the draft.

    We match by team_id + champion since rosters don't have seq.
    """
    for d in draft_actions:
        if d["action"] == "pick" and d["team_id"] == team_id and d["champion"] == champion:
            return d.get("seq") or 0
    return None


def mask_proba(proba: np.ndarray, unavail_indices: set[int]) -> np.ndarray:
    """Zero out unavailable champion indices and renormalise."""
    masked = proba.copy()
    for idx in unavail_indices:
        if 0 <= idx < len(masked):
            masked[idx] = 0.0
    total = masked.sum()
    if total > 0:
        masked /= total
    else:
        # Everything masked — return uniform over remaining
        remaining = np.ones_like(masked)
        for idx in unavail_indices:
            if 0 <= idx < len(remaining):
                remaining[idx] = 0.0
        total_r = remaining.sum()
        masked = remaining / total_r if total_r > 0 else np.ones_like(masked) / len(masked)
    return masked


# ---------------------------------------------------------------------------
# Core metric computation
# ---------------------------------------------------------------------------

def _evaluate_model(
    model,
    test_rosters: list[dict],
    games: dict[str, dict],
    drafts: list[dict],
    *,
    mode: PredictionMode = "naive",
    series_burn_map: dict[str, dict[str, set[str]]] | None = None,
    in_draft_map: dict[str, list[dict]] | None = None,
) -> list[dict]:
    """Evaluate a model on test data. Returns per-player-game result rows.

    Args:
        mode: "naive" (no masking), "series_aware" (mask Fearless burns),
              or "in_draft" (mask burns + earlier draft actions).
        series_burn_map: pre-built {series_id: {game_id: burned_champs}}.
        in_draft_map: pre-built {game_id: [draft_actions]}.
    """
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
        game = games[gid]
        sid = game.get("series_id", r.get("series_id", ""))

        # Apply masking based on mode
        if mode in ("series_aware", "in_draft") and series_burn_map is not None:
            burned = series_burn_map.get(sid, {}).get(gid, set())
            unavail_idx = {champ_to_idx[c] for c in burned if c in champ_to_idx}

            if mode == "in_draft" and in_draft_map is not None:
                draft_actions = in_draft_map.get(gid, [])
                pick_seq = _find_player_draft_seq(
                    draft_actions, pid, r.get("team_id", ""), champ,
                )
                if pick_seq is not None:
                    in_draft_unavail = _get_in_draft_unavailable(draft_actions, pick_seq)
                    unavail_idx |= {champ_to_idx[c] for c in in_draft_unavail if c in champ_to_idx}

            if unavail_idx:
                proba = mask_proba(proba, unavail_idx)

        p_actual = max(float(proba[cidx]), 1e-10)
        ranked = np.argsort(proba)[::-1]
        rank = int(np.where(ranked == cidx)[0][0]) + 1 if cidx in ranked else len(proba)

        results.append({
            "series_id": sid,
            "game_id": gid,
            "game_number": int(game.get("game_number", 0)),
            "player_id": pid,
            "champion": champ,
            "champion_index": cidx,
            "proba": proba.astype(np.float32),
            "started_at": game["started_at"],
            "rank": rank,
            "p_actual": p_actual,
            "log_loss": -math.log(p_actual),
            "top1": int(rank == 1),
            "top3": int(rank <= 3),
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
        "top1": sum(r["top1"] for r in results) / n,
        "top3": sum(r["top3"] for r in results) / n,
        "top5": sum(r["top5"] for r in results) / n,
        "log_loss": sum(r["log_loss"] for r in results) / n,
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


def _calibration(results: list[dict]) -> list[dict]:
    """Of all champions given a chance in each range, how many were really picked."""
    if not results:
        return []
    proba = np.stack([r["proba"] for r in results])
    picked = np.zeros(proba.shape, dtype=bool)
    picked[np.arange(len(results)), [r["champion_index"] for r in results]] = True

    cal = []
    for low, high in itertools.pairwise(CALIBRATION_EDGES):
        inside = (proba >= low) & ((proba < high) | (high == 1.0))
        if not inside.any():
            continue
        cal.append({
            "low": low,
            "high": high,
            "mean_predicted": float(proba[inside].mean()),
            "observed": float(picked[inside].mean()),
            "count": int(inside.sum()),
            "picks": int(picked[inside].sum()),
        })
    return cal


def _summarize(results: list[dict], rng: np.random.Generator) -> dict[str, Any]:
    return {
        "overall": _aggregate_metrics(results),
        "ci_95": {m: _bootstrap_ci(results, m, rng) for m in ("top1", "top3", "top5", "log_loss")},
    }


def _evaluate_all_modes(
    models: dict[str, Any],
    test_rosters: list[dict],
    games: dict[str, dict],
    drafts: list[dict],
    rng: np.random.Generator,
    modes: list[PredictionMode],
    series_burn_map: dict[str, dict[str, set[str]]],
    in_draft_map: dict[str, list[dict]],
) -> dict[str, dict[str, Any]]:
    """Evaluate all models in all modes. Returns {mode_name: {overall, by_gn, ci, ...}}."""
    all_results: dict[str, dict[str, Any]] = {}

    for mode in modes:
        for name, model in models.items():
            key = f"{name}__{mode}" if len(modes) > 1 else name
            pick_results = _evaluate_model(
                model, test_rosters, games, drafts,
                mode=mode,
                series_burn_map=series_burn_map,
                in_draft_map=in_draft_map,
            )
            all_results[key] = {
                **_summarize(pick_results, rng),
                "by_game_number": _aggregate_by_game_number(pick_results),
                "calibration": _calibration(pick_results),
            }

    return all_results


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
    half_life: float = DEFAULT_HALF_LIFE_DAYS,
    alpha: float = DEFAULT_DIRICHLET_ALPHA,
    seed: int = 42,
    modes: list[PredictionMode] | None = None,
) -> dict[str, Any]:
    """Run holdout backtest: train < split_date, test >= split_date."""
    if modes is None:
        modes = ["naive", "series_aware", "in_draft"]

    t0 = time.perf_counter()
    rng = np.random.default_rng(seed)
    champion_index = build_champion_index(rosters, games)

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

    models = {"ember": ember, "global_popularity": popularity, "player_most_played": most_played}

    # Build masking structures from test data
    series_burn_map = _build_series_burn_map(test_rosters, games)
    in_draft_map = _build_in_draft_map(drafts, games)

    all_results = _evaluate_all_modes(
        models, test_rosters, games, drafts, rng, modes,
        series_burn_map, in_draft_map,
    )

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
        "modes": modes,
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
    half_life: float = DEFAULT_HALF_LIFE_DAYS,
    alpha: float = DEFAULT_DIRICHLET_ALPHA,
    seed: int = 42,
    modes: list[PredictionMode] | None = None,
) -> dict[str, Any]:
    """Walk-forward evaluation with Fearless-aware modes."""
    if modes is None:
        modes = ["naive", "series_aware", "in_draft"]

    t0 = time.perf_counter()
    rng = np.random.default_rng(seed)
    champion_index = build_champion_index(rosters, games)

    # Build masking structures from ALL rosters / drafts (they only
    # look at the series structure, not the training data)
    series_burn_map = _build_series_burn_map(rosters, games)
    in_draft_map = _build_in_draft_map(drafts, games)

    # Get all series with their start dates
    series_dates: dict[str, str] = {}
    for _gid, g in games.items():
        sid = g.get("series_id", "")
        started = g.get("started_at", "")
        if started >= start_date and (sid not in series_dates or started < series_dates[sid]):
            series_dates[sid] = started

    sorted_series = sorted(series_dates.items(), key=lambda x: x[1])
    if not sorted_series:
        return {"type": "walk_forward", "error": "No series after start_date"}

    # Refit schedule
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

    # Accumulate results per (model, mode)
    result_keys = [f"{name}__{mode}" for mode in modes for name in ["ember", "global_popularity", "player_most_played"]]
    all_pick_results: dict[str, list[dict]] = {k: [] for k in result_keys}
    total_refits = 0

    for window in refit_windows:
        cutoff = window[0][1]

        ember = EmberPropensityModel(half_life=half_life, alpha=alpha)
        ember.fit(rosters, games, player_roles, champion_index=champion_index, cutoff_date=cutoff)
        popularity = GlobalPopularityBaseline()
        popularity.fit(rosters, games, champion_index=champion_index, cutoff_date=cutoff)
        most_played = PlayerMostPlayedBaseline()
        most_played.fit(rosters, games, champion_index=champion_index, cutoff_date=cutoff)
        total_refits += 1

        window_sids = {sid for sid, _ in window}
        window_gids = {gid for gid, g in games.items() if g.get("series_id", "") in window_sids}
        window_rosters = [r for r in rosters if r["game_id"] in window_gids]

        models = {"ember": ember, "global_popularity": popularity, "player_most_played": most_played}

        # Collect raw results per (model, mode)
        for mode in modes:
            for name, model in models.items():
                key = f"{name}__{mode}"
                raw = _evaluate_model(
                    model, window_rosters, games, drafts,
                    mode=mode,
                    series_burn_map=series_burn_map,
                    in_draft_map=in_draft_map,
                )
                all_pick_results[key].extend(raw)

    # Aggregate per (model, mode)
    final_results: dict[str, dict[str, Any]] = {}
    for key in result_keys:
        pick_results = all_pick_results[key]
        final_results[key] = {
            **_summarize(pick_results, rng),
            "by_game_number": _aggregate_by_game_number(pick_results),
            "calibration": _calibration(pick_results),
        }

    # The settings were tuned on data before this date, so only later series are fully unseen
    later = {
        key: [r for r in rows if r["started_at"] >= TRAIN_TEST_SPLIT_DATE] for key, rows in all_pick_results.items()
    }
    after_tuning = {
        "since": TRAIN_TEST_SPLIT_DATE,
        "series": len({r["series_id"] for r in later[result_keys[0]]}),
        "results": {key: _summarize(rows, rng) for key, rows in later.items()},
    } if later[result_keys[0]] else None

    elapsed = time.perf_counter() - t0
    total_series = sum(len(w) for w in refit_windows)
    total_pg = len(all_pick_results.get(result_keys[0], []))

    return {
        "type": "walk_forward",
        "start_date": start_date,
        "refit_interval_days": refit_days,
        "total_series": total_series,
        "total_player_games": total_pg,
        "total_refits": total_refits,
        "results": final_results,
        "after_tuning": after_tuning,
        "elapsed_s": round(elapsed, 1),
        "params": {"half_life": half_life, "alpha": alpha},
        "modes": modes,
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
    half_life: float = DEFAULT_HALF_LIFE_DAYS,
    alpha: float = DEFAULT_DIRICHLET_ALPHA,
    seed: int = 42,
) -> dict[str, Any]:
    """Run both holdout and walk-forward backtests with all three modes."""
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
