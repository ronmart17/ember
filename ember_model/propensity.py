"""Champion propensity model: P(champion c | player p).

Three models:
1. Ember (recency-weighted counts + Dirichlet smoothing toward role prior)
2. Baseline: global popularity
3. Baseline: player most-played (uniform recency)

All models produce a full probability distribution over champions for each player.
"""

from __future__ import annotations

import copy
import math

import numpy as np

from ember_data.config import DEFAULT_DIRICHLET_ALPHA, DEFAULT_HALF_LIFE_DAYS, ROLES

# ---------------------------------------------------------------------------
# Champion vocabulary — shared index for all models
# ---------------------------------------------------------------------------

def build_champion_index(rosters: list[dict], games: dict[str, dict]) -> list[str]:
    """Return a sorted list of all champion names seen in valid games."""
    champs: set[str] = set()
    for r in rosters:
        if r["game_id"] in games:
            champs.add(r["character_name"])
    return sorted(champs - {""})


# ---------------------------------------------------------------------------
# Recency weighting
# ---------------------------------------------------------------------------

def _parse_ts(ts: str) -> float:
    """Parse an ISO timestamp to a Unix-like day offset (days since epoch-ish)."""
    # We only need relative differences, so just parse YYYY-MM-DDTHH:MM:SS
    from datetime import datetime
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return dt.timestamp() / 86400.0  # days
    except (ValueError, AttributeError):
        return 0.0


def _recency_weight(age_days: float, half_life: float) -> float:
    """Exponential decay weight: exp(-ln2 * age / half_life)."""
    if half_life <= 0:
        return 1.0
    return math.exp(-math.log(2) * age_days / half_life)


# ---------------------------------------------------------------------------
# Ember propensity model
# ---------------------------------------------------------------------------

class EmberPropensityModel:
    """Recency-weighted champion propensity with Dirichlet smoothing toward role prior.

    P(c | player p) = (w_count(p,c) + alpha * role_prior(c, role(p))) / (W(p) + alpha)

    where w_count(p,c) is the recency-weighted count of games where p played c,
    W(p) is the total recency-weighted game count for p, and role_prior(c,r) is the
    normalised frequency of champion c in role r across all players.
    """

    def __init__(
        self,
        half_life: float = DEFAULT_HALF_LIFE_DAYS,
        alpha: float = DEFAULT_DIRICHLET_ALPHA,
    ):
        self.half_life = half_life
        self.alpha = alpha

        # Fitted state
        self.champion_index: list[str] = []
        self._champ_to_idx: dict[str, int] = {}
        self._player_weighted_counts: dict[str, np.ndarray] = {}  # player_id -> array[n_champs]
        self._player_total_weight: dict[str, float] = {}
        self._player_roles: dict[str, str] = {}
        self._role_prior: dict[str, np.ndarray] = {}  # role -> array[n_champs]
        self._is_fitted = False

    def fit(
        self,
        rosters: list[dict],
        games: dict[str, dict],
        player_roles: dict[str, str],
        champion_index: list[str] | None = None,
        *,
        cutoff_date: str | None = None,
        reference_date: str | None = None,
    ) -> EmberPropensityModel:
        """Fit the model on roster data.

        Args:
            rosters: Roster rows (filtered to valid LoL games).
            games: {game_id: game_row}.
            player_roles: {player_id: role}.
            champion_index: Optional pre-built champion list.
            cutoff_date: Only use games with started_at < cutoff_date.
            reference_date: Date from which recency is measured (default: max date in data).
        """
        # Build champion index
        if champion_index is not None:
            self.champion_index = champion_index
        else:
            self.champion_index = build_champion_index(rosters, games)
        n = len(self.champion_index)
        self._champ_to_idx = {c: i for i, c in enumerate(self.champion_index)}
        self._player_roles = dict(player_roles)

        # Filter by cutoff
        filtered = rosters
        if cutoff_date:
            filtered = [
                r for r in filtered
                if r["game_id"] in games and games[r["game_id"]].get("started_at", "") < cutoff_date
            ]

        # Determine reference date for recency
        if reference_date:
            ref_day = _parse_ts(reference_date)
        else:
            dates = [games[r["game_id"]].get("started_at", "") for r in filtered if r["game_id"] in games]
            ref_day = _parse_ts(max(dates)) if dates else 0.0

        # Compute weighted counts per player
        self._player_weighted_counts = {}
        self._player_total_weight = {}

        for r in filtered:
            gid = r["game_id"]
            if gid not in games:
                continue
            pid = r["player_id"]
            champ = r["character_name"]
            cidx = self._champ_to_idx.get(champ)
            if cidx is None:
                continue

            started = games[gid].get("started_at", "")
            age = max(0.0, ref_day - _parse_ts(started))
            w = _recency_weight(age, self.half_life)

            if pid not in self._player_weighted_counts:
                self._player_weighted_counts[pid] = np.zeros(n, dtype=np.float64)
                self._player_total_weight[pid] = 0.0

            self._player_weighted_counts[pid][cidx] += w
            self._player_total_weight[pid] += w

        # Compute role priors
        role_counts: dict[str, np.ndarray] = {r: np.zeros(n, dtype=np.float64) for r in ROLES}
        for r in filtered:
            gid = r["game_id"]
            if gid not in games:
                continue
            pid = r["player_id"]
            role = player_roles.get(pid, "unknown")
            champ = r["character_name"]
            cidx = self._champ_to_idx.get(champ)
            if cidx is None or role not in role_counts:
                continue

            started = games[gid].get("started_at", "")
            age = max(0.0, ref_day - _parse_ts(started))
            w = _recency_weight(age, self.half_life)
            role_counts[role][cidx] += w

        self._role_prior = {}
        for role, counts in role_counts.items():
            total = counts.sum()
            if total > 0:
                self._role_prior[role] = counts / total
            else:
                self._role_prior[role] = np.ones(n, dtype=np.float64) / n

        self._is_fitted = True
        return self

    def predict_proba(self, player_id: str) -> np.ndarray:
        """Return P(champion | player) as an array aligned to champion_index."""
        n = len(self.champion_index)
        if not self._is_fitted:
            return np.ones(n, dtype=np.float64) / n

        counts = self._player_weighted_counts.get(player_id)
        if counts is None:
            # Unknown player: return role prior or uniform
            role = self._player_roles.get(player_id, "unknown")
            return self._role_prior.get(role, np.ones(n, dtype=np.float64) / n).copy()

        role = self._player_roles.get(player_id, "unknown")
        prior = self._role_prior.get(role, np.ones(n, dtype=np.float64) / n)

        # Dirichlet smoothing
        numerator = counts + self.alpha * prior
        denominator = self._player_total_weight.get(player_id, 0.0) + self.alpha
        proba = numerator / denominator

        # Ensure valid distribution
        total = proba.sum()
        if total > 0:
            proba /= total
        else:
            proba = np.ones(n, dtype=np.float64) / n

        return proba

    def with_pseudo_games(self, extra: dict[str, np.ndarray]) -> EmberPropensityModel:
        """A copy with more weighted games for some players. Role priors stay as they are."""
        out = copy.copy(self)
        out._player_weighted_counts = dict(self._player_weighted_counts)
        out._player_total_weight = dict(self._player_total_weight)
        for pid, counts in extra.items():
            out._player_weighted_counts[pid] = self._player_weighted_counts.get(pid, 0.0) + counts
            out._player_total_weight[pid] = self._player_total_weight.get(pid, 0.0) + float(counts.sum())
        return out

    def effective_games(self, player_id: str) -> float:
        """Recency-weighted number of games behind a player's prediction."""
        return self._player_total_weight.get(player_id, 0.0)

    def predict_top_k(self, player_id: str, k: int = 5) -> list[tuple[str, float]]:
        """Return top-k (champion_name, probability) pairs."""
        proba = self.predict_proba(player_id)
        top_idx = np.argsort(proba)[::-1][:k]
        return [(self.champion_index[i], float(proba[i])) for i in top_idx]


# ---------------------------------------------------------------------------
# Baseline: global popularity
# ---------------------------------------------------------------------------

class GlobalPopularityBaseline:
    """P(champion) = frequency of champion across all picks (no player info)."""

    def __init__(self) -> None:
        self.champion_index: list[str] = []
        self._proba: np.ndarray = np.array([])
        self._is_fitted = False

    def fit(
        self,
        rosters: list[dict],
        games: dict[str, dict],
        champion_index: list[str] | None = None,
        *,
        cutoff_date: str | None = None,
    ) -> GlobalPopularityBaseline:
        if champion_index is not None:
            self.champion_index = champion_index
        else:
            self.champion_index = build_champion_index(rosters, games)
        n = len(self.champion_index)
        champ_to_idx = {c: i for i, c in enumerate(self.champion_index)}

        counts = np.zeros(n, dtype=np.float64)
        for r in rosters:
            gid = r["game_id"]
            if gid not in games:
                continue
            if cutoff_date and games[gid].get("started_at", "") >= cutoff_date:
                continue
            cidx = champ_to_idx.get(r["character_name"])
            if cidx is not None:
                counts[cidx] += 1

        total = counts.sum()
        self._proba = counts / total if total > 0 else np.ones(n) / n
        self._is_fitted = True
        return self

    def predict_proba(self, player_id: str) -> np.ndarray:
        """Return global popularity (ignores player_id)."""
        if not self._is_fitted:
            return np.ones(len(self.champion_index)) / max(len(self.champion_index), 1)
        return self._proba.copy()


# ---------------------------------------------------------------------------
# Baseline: player most-played (uniform recency)
# ---------------------------------------------------------------------------

class PlayerMostPlayedBaseline:
    """P(champion | player) proportional to player's raw pick count (no recency)."""

    def __init__(self) -> None:
        self.champion_index: list[str] = []
        self._champ_to_idx: dict[str, int] = {}
        self._player_counts: dict[str, np.ndarray] = {}
        self._global_fallback: np.ndarray = np.array([])
        self._is_fitted = False

    def fit(
        self,
        rosters: list[dict],
        games: dict[str, dict],
        champion_index: list[str] | None = None,
        *,
        cutoff_date: str | None = None,
    ) -> PlayerMostPlayedBaseline:
        if champion_index is not None:
            self.champion_index = champion_index
        else:
            self.champion_index = build_champion_index(rosters, games)
        n = len(self.champion_index)
        self._champ_to_idx = {c: i for i, c in enumerate(self.champion_index)}

        self._player_counts = {}
        global_counts = np.zeros(n, dtype=np.float64)

        for r in rosters:
            gid = r["game_id"]
            if gid not in games:
                continue
            if cutoff_date and games[gid].get("started_at", "") >= cutoff_date:
                continue
            pid = r["player_id"]
            cidx = self._champ_to_idx.get(r["character_name"])
            if cidx is None:
                continue

            if pid not in self._player_counts:
                self._player_counts[pid] = np.zeros(n, dtype=np.float64)
            self._player_counts[pid][cidx] += 1
            global_counts[cidx] += 1

        total = global_counts.sum()
        self._global_fallback = global_counts / total if total > 0 else np.ones(n) / n
        self._is_fitted = True
        return self

    def predict_proba(self, player_id: str) -> np.ndarray:
        if not self._is_fitted:
            return np.ones(len(self.champion_index)) / max(len(self.champion_index), 1)
        counts = self._player_counts.get(player_id)
        if counts is None:
            return self._global_fallback.copy()
        total = counts.sum()
        if total == 0:
            return self._global_fallback.copy()
        return counts / total


# ---------------------------------------------------------------------------
# Ban propensity model (side-aware where sample allows)
# ---------------------------------------------------------------------------

class BanModel:
    """Side-aware ban frequency model.

    Uses side-specific frequencies when sample size >= min_side_samples,
    otherwise falls back to pooled frequencies.
    """

    def __init__(self, min_side_samples: int = 10) -> None:
        self.min_side_samples = min_side_samples
        self.champion_index: list[str] = []
        self._champ_to_idx: dict[str, int] = {}
        # Per-team ban distributions: {team_id: {"blue": array, "red": array, "pooled": array}}
        self._team_bans: dict[str, dict[str, np.ndarray]] = {}
        self._global_bans: np.ndarray = np.array([])
        self._side_counts: dict[str, dict[str, int]] = {}  # {team_id: {"blue": n, "red": n}}
        self._is_fitted = False

    def fit(
        self,
        drafts: list[dict],
        games: dict[str, dict],
        champion_index: list[str],
        *,
        cutoff_date: str | None = None,
    ) -> BanModel:
        self.champion_index = champion_index
        n = len(champion_index)
        self._champ_to_idx = {c: i for i, c in enumerate(champion_index)}

        # Collect bans per team per side
        team_side_counts: dict[str, dict[str, np.ndarray]] = {}
        team_total: dict[str, np.ndarray] = {}
        global_bans = np.zeros(n, dtype=np.float64)
        side_n: dict[str, dict[str, int]] = {}

        for d in drafts:
            if d["action"] != "ban":
                continue
            gid = d["game_id"]
            if gid not in games:
                continue
            if cutoff_date and games[gid].get("started_at", "") >= cutoff_date:
                continue
            cidx = self._champ_to_idx.get(d["champion"])
            if cidx is None:
                continue
            tid = d["team_id"]
            side = _get_team_side_from_game(games[gid], tid) or "unknown"

            if tid not in team_side_counts:
                team_side_counts[tid] = {"blue": np.zeros(n), "red": np.zeros(n)}
                team_total[tid] = np.zeros(n)
                side_n[tid] = {"blue": 0, "red": 0}

            if side in ("blue", "red"):
                team_side_counts[tid][side][cidx] += 1
                side_n[tid][side] += 1
            team_total[tid][cidx] += 1
            global_bans[cidx] += 1

        # Normalize
        g_total = global_bans.sum()
        self._global_bans = global_bans / g_total if g_total > 0 else np.ones(n) / n

        self._team_bans = {}
        self._side_counts = side_n
        for tid in team_side_counts:
            pooled_total = team_total[tid].sum()
            pooled = team_total[tid] / pooled_total if pooled_total > 0 else self._global_bans.copy()
            blue_total = team_side_counts[tid]["blue"].sum()
            blue = team_side_counts[tid]["blue"] / blue_total if blue_total > 0 else pooled.copy()
            red_total = team_side_counts[tid]["red"].sum()
            red = team_side_counts[tid]["red"] / red_total if red_total > 0 else pooled.copy()
            self._team_bans[tid] = {"blue": blue, "red": red, "pooled": pooled}

        self._is_fitted = True
        return self

    def predict_ban_proba(self, team_id: str, side: str | None = None) -> np.ndarray:
        """Return ban probability distribution for a team, optionally side-specific."""
        if not self._is_fitted:
            return np.ones(len(self.champion_index)) / max(len(self.champion_index), 1)

        bans = self._team_bans.get(team_id)
        if bans is None:
            return self._global_bans.copy()

        if side in ("blue", "red"):
            n_side = self._side_counts.get(team_id, {}).get(side, 0)
            if n_side >= self.min_side_samples:
                return bans[side].copy()

        return bans["pooled"].copy()


def _get_team_side_from_game(game: dict, team_id: str) -> str | None:
    if game.get("team1_id") == team_id:
        return game.get("team1_side")
    if game.get("team2_id") == team_id:
        return game.get("team2_side")
    return None
