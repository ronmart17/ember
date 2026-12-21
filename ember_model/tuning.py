"""Hyperparameter tuning for the Ember propensity model.

Grid search over half_life and alpha using a chronological validation split
carved from the training data (data before TRAIN_TEST_SPLIT_DATE).
Optimizes mean log-loss on the validation set.
"""

from __future__ import annotations

import logging
import math
import time
from typing import Any

from ember_data.config import TRAIN_TEST_SPLIT_DATE
from ember_model.propensity import EmberPropensityModel, build_champion_index

logger = logging.getLogger(__name__)

HALF_LIFE_GRID = [30, 60, 90, 120, 180]
ALPHA_GRID = [0.5, 1.0, 2.0, 5.0, 10.0, 20.0]

# Chronological 80/20 split within training data
VALIDATION_FRAC = 0.20


def _compute_log_loss(
    model: EmberPropensityModel,
    eval_rosters: list[dict],
    games: dict[str, dict],
) -> float:
    """Mean negative log-likelihood of actual picks under the model."""
    champ_to_idx = model._champ_to_idx
    total_ll = 0.0
    n = 0
    for r in eval_rosters:
        gid = r["game_id"]
        if gid not in games:
            continue
        pid = r["player_id"]
        champ = r["character_name"]
        cidx = champ_to_idx.get(champ)
        if cidx is None:
            continue

        proba = model.predict_proba(pid)
        p = max(proba[cidx], 1e-10)  # clip to avoid log(0)
        total_ll += -math.log(p)
        n += 1

    return total_ll / n if n > 0 else float("inf")


def tune_hyperparameters(
    rosters: list[dict],
    games: dict[str, dict],
    player_roles: dict[str, str],
    *,
    train_cutoff: str = TRAIN_TEST_SPLIT_DATE,
) -> dict[str, Any]:
    """Grid search for best half_life and alpha.

    Uses data before train_cutoff only. Splits that into train (80%) and
    validation (20%) chronologically.

    Returns:
        {
            "best_half_life": float,
            "best_alpha": float,
            "best_log_loss": float,
            "grid_results": [{half_life, alpha, log_loss}, ...],
            "train_games": int,
            "val_games": int,
            "elapsed_s": float,
        }
    """
    t0 = time.perf_counter()

    # Filter to training period only
    train_rosters = [
        r for r in rosters
        if r["game_id"] in games and games[r["game_id"]].get("started_at", "") < train_cutoff
    ]
    train_game_ids = {r["game_id"] for r in train_rosters}
    train_games_sorted = sorted(train_game_ids, key=lambda g: games[g].get("started_at", ""))

    # Chronological split: first 80% for fitting, last 20% for validation
    split_idx = int(len(train_games_sorted) * (1 - VALIDATION_FRAC))
    fit_game_ids = set(train_games_sorted[:split_idx])
    val_game_ids = set(train_games_sorted[split_idx:])

    fit_rosters = [r for r in train_rosters if r["game_id"] in fit_game_ids]
    val_rosters = [r for r in train_rosters if r["game_id"] in val_game_ids]

    # Determine the split date for the model's cutoff
    fit_dates = [games[g].get("started_at", "") for g in fit_game_ids]
    fit_cutoff = max(fit_dates) if fit_dates else train_cutoff

    champion_index = build_champion_index(rosters, games)

    best_ll = float("inf")
    best_hl = HALF_LIFE_GRID[0]
    best_alpha = ALPHA_GRID[0]
    grid_results: list[dict] = []

    for hl in HALF_LIFE_GRID:
        for alpha in ALPHA_GRID:
            model = EmberPropensityModel(half_life=hl, alpha=alpha)
            model.fit(
                fit_rosters, games, player_roles,
                champion_index=champion_index,
                cutoff_date=None,  # already filtered
                reference_date=fit_cutoff,
            )
            ll = _compute_log_loss(model, val_rosters, games)
            grid_results.append({"half_life": hl, "alpha": alpha, "log_loss": round(ll, 4)})
            if ll < best_ll:
                best_ll = ll
                best_hl = hl
                best_alpha = alpha

    elapsed = time.perf_counter() - t0
    logger.info(
        "Tuning done in %.1fs: best half_life=%d, alpha=%.1f, log_loss=%.4f (train=%d, val=%d games)",
        elapsed, best_hl, best_alpha, best_ll, len(fit_game_ids), len(val_game_ids),
    )

    return {
        "best_half_life": best_hl,
        "best_alpha": best_alpha,
        "best_log_loss": round(best_ll, 4),
        "grid_results": grid_results,
        "train_games": len(fit_game_ids),
        "val_games": len(val_game_ids),
        "elapsed_s": round(elapsed, 1),
    }
