"""Single-game draft simulator following official tournament draft order.

Respects:
- Not banned this game
- Not picked this game
- Not burned earlier in the series (Fearless)
- One champion per role

The official draft order (20 actions):
  Phase 1 bans:  B B B R R R          (seq 1-6)
  Phase 1 picks: B R R B B R          (seq 7-12)
  Phase 2 bans:  R R B B              (seq 13-16)
  Phase 2 picks: R B B R              (seq 17-20)
"""

from __future__ import annotations

import numpy as np

from ember_data.champions import get_champion_role
from ember_data.config import ROLES
from ember_model.propensity import BanModel, EmberPropensityModel

# Official draft sequence: (side, action_type)
# side: 0 = blue, 1 = red
DRAFT_ORDER: list[tuple[int, str]] = [
    # Phase 1 bans
    (0, "ban"), (0, "ban"), (0, "ban"),
    (1, "ban"), (1, "ban"), (1, "ban"),
    # Phase 1 picks
    (0, "pick"), (1, "pick"), (1, "pick"),
    (0, "pick"), (0, "pick"), (1, "pick"),
    # Phase 2 bans
    (1, "ban"), (1, "ban"),
    (0, "ban"), (0, "ban"),
    # Phase 2 picks
    (1, "pick"), (0, "pick"), (0, "pick"),
    (1, "pick"),
]

assert len(DRAFT_ORDER) == 20


def simulate_draft(
    blue_model: EmberPropensityModel,
    red_model: EmberPropensityModel,
    blue_players: list[tuple[str, str]],  # [(player_id, role), ...]
    red_players: list[tuple[str, str]],
    champion_index: list[str],
    grid_to_ddragon: dict[str, str],
    rng: np.random.Generator,
    *,
    burned: set[str] | None = None,
    ban_model: BanModel | None = None,
    blue_team_id: str = "",
    red_team_id: str = "",
    locked_actions: dict[int, tuple[str, str]] | None = None,
) -> dict:
    """Simulate a single-game draft.

    Args:
        blue_model, red_model: Propensity models for blue/red team.
        blue_players: List of (player_id, role) for blue team (5 players).
        red_players: List of (player_id, role) for red team (5 players).
        champion_index: Sorted list of all champion names.
        grid_to_ddragon: {grid_name: ddragon_key} for role lookup.
        rng: numpy random generator (for reproducibility).
        burned: Champions already burned in this series (Fearless).
        ban_model: Optional side-aware ban model.
        blue_team_id, red_team_id: Team IDs for ban model lookup.
        locked_actions: Optional {seq_0indexed: ("pick"/"ban", champion)} to force.

    Returns:
        {
            "actions": [(seq, side, action, champion, player_id_or_none), ...],
            "blue_picks": {role: champion},
            "red_picks": {role: champion},
            "bans": [champion, ...],
            "role_fallbacks": int,
        }
    """
    n = len(champion_index)
    champ_to_idx = {c: i for i, c in enumerate(champion_index)}

    burned_set = set(burned) if burned else set()
    banned_this_game: set[str] = set()
    picked_this_game: set[str] = set()
    blue_filled_roles: set[str] = set()
    red_filled_roles: set[str] = set()
    blue_picks: dict[str, str] = {}
    red_picks: dict[str, str] = {}

    actions: list[tuple[int, int, str, str, str | None]] = []
    role_fallbacks = 0
    locked = locked_actions or {}

    # Pre-build role-to-player mapping
    blue_role_map = {role: pid for pid, role in blue_players}
    red_role_map = {role: pid for pid, role in red_players}

    # Build unavailability mask (burned + will be updated as we go)
    unavail = np.zeros(n, dtype=bool)
    for c in burned_set:
        idx = champ_to_idx.get(c)
        if idx is not None:
            unavail[idx] = True

    for seq, (side, action_type) in enumerate(DRAFT_ORDER):
        # Check for locked action
        if seq in locked:
            forced_action, forced_champ = locked[seq]
            idx = champ_to_idx.get(forced_champ)
            if idx is not None and not unavail[idx]:
                if forced_action == "ban":
                    banned_this_game.add(forced_champ)
                    unavail[idx] = True
                    actions.append((seq, side, "ban", forced_champ, None))
                else:
                    picked_this_game.add(forced_champ)
                    unavail[idx] = True
                    # Assign to a role
                    players = blue_players if side == 0 else red_players
                    filled = blue_filled_roles if side == 0 else red_filled_roles
                    picks_dict = blue_picks if side == 0 else red_picks
                    role = _get_champion_role_name(forced_champ, grid_to_ddragon)
                    if role in filled or role == "unknown":
                        unfilled = [r for r in ROLES if r not in filled]
                        role = unfilled[0] if unfilled else "unknown"
                    filled.add(role)
                    picks_dict[role] = forced_champ
                    pid = (blue_role_map if side == 0 else red_role_map).get(role)
                    actions.append((seq, side, "pick", forced_champ, pid))
                continue

        if action_type == "ban":
            champ = _sample_ban(
                side, unavail, champion_index, champ_to_idx, n,
                ban_model, blue_team_id, red_team_id,
                blue_model, red_model, blue_players, red_players,
                blue_filled_roles, red_filled_roles,
                rng,
            )
            if champ:
                idx = champ_to_idx[champ]
                banned_this_game.add(champ)
                unavail[idx] = True
                actions.append((seq, side, "ban", champ, None))
        else:
            # Pick
            model = blue_model if side == 0 else red_model
            players = blue_players if side == 0 else red_players
            filled = blue_filled_roles if side == 0 else red_filled_roles
            picks_dict = blue_picks if side == 0 else red_picks
            role_map = blue_role_map if side == 0 else red_role_map

            champ, role, pid, is_fallback = _sample_pick(
                model, players, filled, role_map, unavail,
                champion_index, champ_to_idx, grid_to_ddragon, n, rng,
            )

            if champ:
                idx = champ_to_idx[champ]
                picked_this_game.add(champ)
                unavail[idx] = True
                filled.add(role)
                picks_dict[role] = champ
                if is_fallback:
                    role_fallbacks += 1
                actions.append((seq, side, "pick", champ, pid))

    return {
        "actions": actions,
        "blue_picks": blue_picks,
        "red_picks": red_picks,
        "bans": sorted(banned_this_game),
        "role_fallbacks": role_fallbacks,
    }


def _sample_ban(
    side: int,
    unavail: np.ndarray,
    champion_index: list[str],
    champ_to_idx: dict[str, int],
    n: int,
    ban_model: BanModel | None,
    blue_tid: str,
    red_tid: str,
    blue_prop: EmberPropensityModel,
    red_prop: EmberPropensityModel,
    blue_players: list[tuple[str, str]],
    red_players: list[tuple[str, str]],
    blue_filled: set[str],
    red_filled: set[str],
    rng: np.random.Generator,
) -> str | None:
    """Sample a ban targeting the opponent's strongest available champions."""
    acting_tid = blue_tid if side == 0 else red_tid
    acting_side = "blue" if side == 0 else "red"

    # Start with ban model distribution if available
    if ban_model is not None:
        ban_proba = ban_model.predict_ban_proba(acting_tid, acting_side)
    else:
        ban_proba = np.ones(n, dtype=np.float64) / n

    # Weight by opponent's propensity (ban what hurts them most)
    opp_model = red_prop if side == 0 else blue_prop
    opp_players = red_players if side == 0 else blue_players
    opp_aggregate = np.zeros(n, dtype=np.float64)
    for pid, _role in opp_players:
        opp_aggregate += opp_model.predict_proba(pid)
    opp_aggregate /= max(len(opp_players), 1)

    # Combine: ban_proba * opponent_propensity
    combined = ban_proba * opp_aggregate
    combined[unavail] = 0.0

    total = combined.sum()
    if total <= 0:
        # Fallback: uniform over available
        combined = np.ones(n, dtype=np.float64)
        combined[unavail] = 0.0
        total = combined.sum()
        if total <= 0:
            return None

    combined /= total
    idx = rng.choice(n, p=combined)
    return champion_index[idx]


def _sample_pick(
    model: EmberPropensityModel,
    players: list[tuple[str, str]],
    filled: set[str],
    role_map: dict[str, str],
    unavail: np.ndarray,
    champion_index: list[str],
    champ_to_idx: dict[str, int],
    grid_to_ddragon: dict[str, str],
    n: int,
    rng: np.random.Generator,
) -> tuple[str | None, str, str | None, bool]:
    """Sample a pick respecting role constraints.

    Returns (champion, role, player_id, is_role_fallback).
    """
    unfilled = [r for r in ROLES if r not in filled]
    if not unfilled:
        return None, "unknown", None, False

    # Try each unfilled role, pick the one with highest model support
    best_role = unfilled[0]
    best_pid = role_map.get(best_role)
    is_fallback = False

    # Choose role: use the player with highest max propensity for available champs
    best_max_p = -1.0
    for role in unfilled:
        pid = role_map.get(role)
        if pid is None:
            continue
        proba = model.predict_proba(pid)
        # Mask: only champions available AND matching this role
        role_mask = _build_role_mask(champion_index, grid_to_ddragon, role)
        masked = proba * role_mask * (~unavail).astype(np.float64)
        max_p = masked.max()
        if max_p > best_max_p:
            best_max_p = max_p
            best_role = role
            best_pid = pid

    # Now sample a champion for best_role
    pid = best_pid or role_map.get(best_role)
    if pid is None:
        # No player for this role — pick anyone
        pid = players[0][0] if players else None

    if pid is None:
        return None, best_role, None, False

    proba = model.predict_proba(pid)
    role_mask = _build_role_mask(champion_index, grid_to_ddragon, best_role)
    masked = proba * role_mask * (~unavail).astype(np.float64)
    total = masked.sum()

    if total <= 0:
        # Role fallback: allow any available champion
        is_fallback = True
        masked = proba * (~unavail).astype(np.float64)
        total = masked.sum()
        if total <= 0:
            # Truly nothing available — uniform
            masked = (~unavail).astype(np.float64)
            total = masked.sum()
            if total <= 0:
                return None, best_role, pid, True

    masked /= total
    idx = rng.choice(n, p=masked)
    return champion_index[idx], best_role, pid, is_fallback


# Cache for role masks to avoid rebuilding every call
_role_mask_cache: dict[str, np.ndarray] = {}


def _build_role_mask(
    champion_index: list[str],
    grid_to_ddragon: dict[str, str],
    role: str,
) -> np.ndarray:
    """Return a boolean mask of champions matching the given role."""
    cache_key = f"{id(champion_index)}_{role}"
    if cache_key in _role_mask_cache:
        return _role_mask_cache[cache_key]

    mask = np.zeros(len(champion_index), dtype=np.float64)
    for i, champ in enumerate(champion_index):
        ddragon_key = grid_to_ddragon.get(champ)
        if get_champion_role(champ, ddragon_key) == role:
            mask[i] = 1.0

    # If no champions match this role, allow all (better than empty)
    if mask.sum() == 0:
        mask[:] = 1.0

    _role_mask_cache[cache_key] = mask
    return mask


def _get_champion_role_name(champ: str, grid_to_ddragon: dict[str, str]) -> str:
    ddragon_key = grid_to_ddragon.get(champ)
    return get_champion_role(champ, ddragon_key)
