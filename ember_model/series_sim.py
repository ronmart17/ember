"""Monte Carlo series simulator (Bo3/Bo5) with Fearless constraints.

Vectorized across simulations: all N series simulate each draft step in
parallel using batched numpy operations.
Target: < 3s for 5,000 Bo5 on a laptop.

Outputs:
- Per-player pool health at game g
- Per-champion burn probability by game g
- Save / Burn / Ban recommendations with reasons and numbers
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from typing import Any

import numpy as np

from ember_data.champions import get_champion_role
from ember_model.draft_sim import DRAFT_ORDER
from ember_model.propensity import BanModel, EmberPropensityModel

logger = logging.getLogger(__name__)


def _vectorized_sample(proba_base: np.ndarray, unavail: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Sample one champion per simulation from masked distributions.

    Args:
        proba_base: shape (n_champs,) — base probability vector
        unavail: shape (N, n_champs) — boolean, True = unavailable
        rng: numpy random generator

    Returns:
        choices: shape (N,) — index of chosen champion per sim
    """
    n_sims = unavail.shape[0]
    n_champs = unavail.shape[1]

    # Broadcast and mask
    masked = proba_base[np.newaxis, :] * (~unavail).astype(np.float64)  # (N, n_champs)

    # Normalize per sim
    row_sums = masked.sum(axis=1, keepdims=True)
    # Handle zero-sum rows (all unavailable) — use uniform
    zero_mask = (row_sums < 1e-10).squeeze()
    if zero_mask.any():
        fallback = (~unavail[zero_mask]).astype(np.float64)
        fb_sums = fallback.sum(axis=1, keepdims=True)
        fb_sums = np.maximum(fb_sums, 1e-10)
        masked[zero_mask] = fallback / fb_sums
        row_sums[zero_mask] = 1.0

    probs = masked / row_sums  # (N, n_champs)

    # Cumulative trick for vectorized sampling
    cumsum = probs.cumsum(axis=1)  # (N, n_champs)
    u = rng.random(n_sims)[:, np.newaxis]  # (N, 1)
    choices = (cumsum < u).sum(axis=1)  # (N,)
    return np.minimum(choices, n_champs - 1).astype(np.int64)


def simulate_series(
    blue_model: EmberPropensityModel,
    red_model: EmberPropensityModel,
    blue_players: list[tuple[str, str]],
    red_players: list[tuple[str, str]],
    champion_index: list[str],
    grid_to_ddragon: dict[str, str],
    *,
    n_sims: int = 5000,
    best_of: int = 5,
    seed: int | None = None,
    ban_model: BanModel | None = None,
    blue_team_id: str = "",
    red_team_id: str = "",
    locked_games: dict[int, dict[int, tuple[str, str]]] | None = None,
    pre_burned: set[str] | None = None,
) -> dict[str, Any]:
    """Simulate N full series under Fearless, vectorized across simulations."""
    t0 = time.perf_counter()
    wins_needed = (best_of + 1) // 2
    max_games = best_of
    rng = np.random.default_rng(seed)
    n_champs = len(champion_index)
    champ_to_idx = {c: i for i, c in enumerate(champion_index)}
    all_players = blue_players + red_players

    # Pre-compute base probability vectors for each player
    player_proba: dict[str, np.ndarray] = {}
    for pid, _role in blue_players:
        player_proba[pid] = blue_model.predict_proba(pid)
    for pid, _role in red_players:
        player_proba[pid] = red_model.predict_proba(pid)

    # Pre-compute role masks
    role_masks: dict[str, np.ndarray] = {}
    for role in ["top", "jungle", "mid", "bot", "support"]:
        mask = np.zeros(n_champs, dtype=np.float64)
        for i, champ in enumerate(champion_index):
            ddragon_key = grid_to_ddragon.get(champ)
            if get_champion_role(champ, ddragon_key) == role:
                mask[i] = 1.0
        if mask.sum() == 0:
            mask[:] = 1.0
        role_masks[role] = mask

    # Pre-compute ban probability (combined: team ban tendency * opponent aggregate)
    ban_proba_blue = np.ones(n_champs, dtype=np.float64) / n_champs
    ban_proba_red = np.ones(n_champs, dtype=np.float64) / n_champs
    if ban_model is not None:
        ban_proba_blue = ban_model.predict_ban_proba(blue_team_id, "blue")
        ban_proba_red = ban_model.predict_ban_proba(red_team_id, "red")
    # Weight bans by opponent propensity
    opp_agg_blue = np.zeros(n_champs, dtype=np.float64)  # blue bans targeting red
    for pid, _role in red_players:
        opp_agg_blue += player_proba[pid]
    opp_agg_blue /= max(len(red_players), 1)
    ban_proba_blue = ban_proba_blue * opp_agg_blue
    total = ban_proba_blue.sum()
    if total > 0:
        ban_proba_blue /= total

    opp_agg_red = np.zeros(n_champs, dtype=np.float64)
    for pid, _role in blue_players:
        opp_agg_red += player_proba[pid]
    opp_agg_red /= max(len(blue_players), 1)
    ban_proba_red = ban_proba_red * opp_agg_red
    total = ban_proba_red.sum()
    if total > 0:
        ban_proba_red /= total

    # Map roles to pick order: for each team, determine which role picks in each slot
    # We use a simple greedy: pick the unfilled role with highest model support
    blue_role_to_pid = {role: pid for pid, role in blue_players}
    red_role_to_pid = {role: pid for pid, role in red_players}

    # Pre-compute combined probabilities for each player+role (player proba * role mask)
    player_role_proba: dict[str, np.ndarray] = {}
    for pid, role in all_players:
        base = player_proba[pid]
        rmask = role_masks.get(role, np.ones(n_champs))
        combined = base * rmask
        total = combined.sum()
        if total > 0:
            combined /= total
        else:
            combined = base.copy()
            total = combined.sum()
            if total > 0:
                combined /= total
        player_role_proba[pid] = combined

    # Comfort champions per player (> 2% probability)
    comfort_champs: dict[str, set[int]] = {}
    for pid, _role in all_players:
        proba = player_proba[pid]
        comfort_champs[pid] = set(np.where(proba > 0.02)[0].tolist())

    # Pre-burned
    pre_burned_mask = np.zeros(n_champs, dtype=bool)
    if pre_burned:
        for c in pre_burned:
            idx = champ_to_idx.get(c)
            if idx is not None:
                pre_burned_mask[idx] = True

    # Draft order: build pick schedule
    # For picks: determine which player (by role) picks at each step
    pick_schedule: list[tuple[int, str, str, np.ndarray]] = []  # (step_idx, side, pid, proba)
    blue_pick_count = 0
    red_pick_count = 0
    roles_list = ["top", "jungle", "mid", "bot", "support"]
    for step_idx, (side, action) in enumerate(DRAFT_ORDER):
        if action == "pick":
            if side == 0:
                role = roles_list[blue_pick_count] if blue_pick_count < 5 else "top"
                pid = blue_role_to_pid.get(role, blue_players[0][0])
                blue_pick_count += 1
            else:
                role = roles_list[red_pick_count] if red_pick_count < 5 else "top"
                pid = red_role_to_pid.get(role, red_players[0][0])
                red_pick_count += 1
            pick_schedule.append((step_idx, "blue" if side == 0 else "red", pid, player_role_proba[pid]))

    # Accumulators
    burn_count = np.zeros((max_games + 1, n_champs), dtype=np.int64)
    pool_avail: dict[int, dict[str, list[int]]] = {g: defaultdict(list) for g in range(1, max_games + 1)}
    total_role_fallbacks = 0

    # --- Main simulation loop: vectorized across N sims ---
    # State: burned (N, n_champs) tracks all picks across games
    burned = np.tile(pre_burned_mask, (n_sims, 1))  # (N, n_champs)
    blue_wins = np.zeros(n_sims, dtype=np.int32)
    red_wins = np.zeros(n_sims, dtype=np.int32)

    for game_num in range(1, max_games + 1):
        # Which sims are still active?
        active = (blue_wins < wins_needed) & (red_wins < wins_needed)
        n_active = active.sum()
        if n_active == 0:
            break

        # Per-game unavailability: starts from burned
        unavail = burned[active].copy()  # (n_active, n_champs)

        # Track picks this game for updating burn state
        game_picks = np.zeros((n_active, n_champs), dtype=bool)

        # Simulate the 20-step draft
        for step_idx, (side, action) in enumerate(DRAFT_ORDER):
            if action == "ban":
                ban_proba = ban_proba_blue if side == 0 else ban_proba_red
                choices = _vectorized_sample(ban_proba, unavail, rng)
                # Mark banned as unavailable
                unavail[np.arange(n_active), choices] = True
            else:
                # Find the matching pick schedule entry
                for ps_idx, _ps_side, _ps_pid, ps_proba in pick_schedule:
                    if ps_idx == step_idx:
                        # Sample pick
                        choices = _vectorized_sample(ps_proba, unavail, rng)
                        # Check for role fallbacks (where the chosen champ
                        # has 0 prob in the role-specific distribution)
                        chosen_probs = ps_proba[choices]
                        total_role_fallbacks += int((chosen_probs < 1e-10).sum())
                        # Mark picked
                        unavail[np.arange(n_active), choices] = True
                        game_picks[np.arange(n_active), choices] = True
                        break

        # Update burned state
        burned[active] |= game_picks

        # Record burn counts: for each future game, count burned champs
        for g in range(game_num, max_games + 1):
            burn_count[g] += burned[active].sum(axis=0).astype(np.int64)

        # Record pool availability
        for pid, _role in all_players:
            comfort = comfort_champs.get(pid, set())
            if not comfort:
                continue
            comfort_arr = np.array(list(comfort), dtype=np.int64)
            # Count how many comfort champs are NOT burned per active sim
            burned_comfort = burned[active][:, comfort_arr]  # (n_active, n_comfort)
            available = (~burned_comfort).sum(axis=1)  # (n_active,)
            pool_avail[game_num][pid].extend(available.tolist())

        # Determine winner (coin flip with slight blue advantage)
        outcomes = rng.random(n_active) < 0.52
        active_indices = np.where(active)[0]
        blue_wins[active_indices[outcomes]] += 1
        red_wins[active_indices[~outcomes]] += 1

    elapsed = time.perf_counter() - t0

    # Compute outputs
    # Normalize burn counts (divide by number of active sims at each game)
    burn_probs: dict[int, list[tuple[str, float]]] = {}
    for g in range(1, max_games + 1):
        probs = burn_count[g].astype(np.float64) / max(n_sims, 1)
        top_indices = np.argsort(probs)[::-1][:20]
        burn_probs[g] = [(champion_index[i], float(probs[i])) for i in top_indices if probs[i] > 0.01]

    # Pool health
    pool_health: dict[int, dict[str, dict[str, float]]] = {}
    for g in range(1, max_games + 1):
        pool_health[g] = {}
        for pid, _role in all_players:
            vals = pool_avail[g].get(pid, [])
            if vals:
                arr = np.array(vals, dtype=np.float64)
                pool_health[g][pid] = {
                    "mean_available": round(float(arr.mean()), 2),
                    "pct_gte_3": round(float((arr >= 3).mean()) * 100, 1),
                    "pct_gte_5": round(float((arr >= 5).mean()) * 100, 1),
                }

    # Generate recommendations
    recommendations = _generate_recommendations(
        blue_model, red_model, blue_players, red_players,
        champion_index, grid_to_ddragon, burn_probs, pool_health,
        best_of, comfort_champs, champ_to_idx,
    )

    return {
        "n_sims": n_sims,
        "best_of": best_of,
        "seed": seed,
        "elapsed_s": round(elapsed, 3),
        "burn_probs": burn_probs,
        "pool_health": pool_health,
        "recommendations": recommendations,
        "role_fallbacks": total_role_fallbacks,
        "role_fallback_rate": round(
            total_role_fallbacks / max(n_sims * max_games * 10, 1), 4
        ),
    }


def _generate_recommendations(
    blue_model: EmberPropensityModel,
    red_model: EmberPropensityModel,
    blue_players: list[tuple[str, str]],
    red_players: list[tuple[str, str]],
    champion_index: list[str],
    grid_to_ddragon: dict[str, str],
    burn_probs: dict[int, list[tuple[str, float]]],
    pool_health: dict[int, dict[str, dict[str, float]]],
    best_of: int,
    comfort_champs: dict[str, set[int]],
    champ_to_idx: dict[str, int],
) -> list[dict[str, Any]]:
    """Generate Save / Burn / Ban recommendations for game 1."""
    recommendations: list[dict[str, Any]] = []
    max_game = best_of

    # -- SAVE recommendations --
    for pid, role in blue_players:
        proba = blue_model.predict_proba(pid)
        top_5 = np.argsort(proba)[::-1][:5]
        for cidx in top_5:
            champ = champion_index[cidx]
            late_burn_prob = 0.0
            if max_game in burn_probs:
                for c, p in burn_probs[max_game]:
                    if c == champ:
                        late_burn_prob = p
                        break
            if proba[cidx] > 0.05 and late_burn_prob < 0.4:
                recommendations.append({
                    "type": "save",
                    "champion": champ,
                    "player": pid,
                    "role": role,
                    "reason": (
                        f"{champ} is a top pick for {role} "
                        f"(propensity {proba[cidx]:.0%}) and only "
                        f"{late_burn_prob:.0%} likely to be burned by Game {max_game}. "
                        f"Save for a later game when the pool is thinner."
                    ),
                    "propensity": round(float(proba[cidx]), 3),
                    "late_burn_prob": round(late_burn_prob, 3),
                })

    # -- BURN recommendations --
    if 1 in burn_probs:
        for champ, prob in burn_probs[1][:10]:
            if prob > 0.5:
                recommendations.append({
                    "type": "burn",
                    "champion": champ,
                    "reason": (
                        f"{champ} has a {prob:.0%} chance of being picked or banned in Game 1. "
                        f"Use it early rather than risk losing it."
                    ),
                    "burn_probability_g1": round(prob, 3),
                })

    # -- BAN recommendations --
    for pid, role in red_players:
        proba = red_model.predict_proba(pid)
        top_3 = np.argsort(proba)[::-1][:3]
        for cidx in top_3:
            champ = champion_index[cidx]
            if proba[cidx] > 0.08:
                n_comfort = len(comfort_champs.get(pid, set()))
                recommendations.append({
                    "type": "ban",
                    "champion": champ,
                    "target_player": pid,
                    "target_role": role,
                    "reason": (
                        f"Banning {champ} removes a key {role} pick "
                        f"(opponent propensity {proba[cidx]:.0%}). "
                        f"This player has {n_comfort} comfort picks — "
                        f"{'shallow pool, high impact' if n_comfort < 5 else 'deep pool but still a priority'}."
                    ),
                    "opponent_propensity": round(float(proba[cidx]), 3),
                    "opponent_pool_depth": n_comfort,
                })

    recommendations.sort(
        key=lambda r: -(
            r.get("propensity", 0) + r.get("opponent_propensity", 0) + r.get("burn_probability_g1", 0)
        )
    )
    return recommendations[:20]
