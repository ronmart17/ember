"""Monte Carlo series simulator (Bo3/Bo5) under hard Fearless.

Every simulated series plays all its remaining games, so a figure for game 5 reads
"if game 5 is played". Nobody wins or loses here: Ember does not predict winners.

All series advance together, one draft action at a time, as numpy batches. The random
numbers are drawn up front per action, so two runs with the same seed differ only
because of what was locked in them.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np

OUR, OPPONENT = 0, 1
BLUE, RED = "blue", "red"

# Official tournament draft: (side, action)
DRAFT_ORDER: list[tuple[str, str]] = [
    (BLUE, "ban"), (RED, "ban"), (BLUE, "ban"), (RED, "ban"), (BLUE, "ban"), (RED, "ban"),
    (BLUE, "pick"), (RED, "pick"), (RED, "pick"), (BLUE, "pick"), (BLUE, "pick"), (RED, "pick"),
    (RED, "ban"), (BLUE, "ban"), (RED, "ban"), (BLUE, "ban"),
    (RED, "pick"), (BLUE, "pick"), (BLUE, "pick"), (RED, "pick"),
]


@dataclass(frozen=True)
class Team:
    """Five players and what they are likely to do. Arrays follow the champion index."""

    players: list[str]
    pick_proba: np.ndarray  # (5, champions)
    comfort: np.ndarray  # (5, champions), bool
    ban_proba: dict[str, np.ndarray]  # by side, before weighing in the opponent
    # What the other team expects from their official games, if it differs from pick_proba
    known_proba: np.ndarray | None = None


@dataclass(frozen=True)
class Lock:
    """Something assumed to happen. A locked pick is kept out of every earlier game."""

    game: int
    team: int
    action: str  # "pick" or "ban"
    champion: int
    player: int | None = None  # slot in the team, for picks


@dataclass(frozen=True)
class Intent:
    """Our plan for a champion: hold it until this game, then take it if it is still there."""

    game: int
    player: int
    champion: int


@dataclass
class Simulation:
    games: list[int]
    open_before: np.ndarray  # (games, sims, champions): not burned when the game starts
    picks: np.ndarray  # (games, sims, 2 teams, 5 players): champion index
    bans: np.ndarray  # (games, sims, 2 teams, 5): champion index

    def pool_left(self, team: Team, game: int) -> np.ndarray:
        """Share of each player's usual picks not burned when a game starts: (sims, 5)."""
        total = team.pick_proba.sum(axis=1)
        return self.open_before[self.games.index(game)].astype(np.float32) @ team.pick_proba.T / total

    def comfort_rate(self, team: Team, which: int, game: int) -> np.ndarray:
        """How often each player ends up on a comfort champion in a game: (5,)."""
        picks = self.picks[self.games.index(game), :, which]
        return np.array([team.comfort[p][picks[:, p]].mean() for p in range(5)])

    def comfort_left(self, team: Team, game: int) -> np.ndarray:
        """Comfort champions not burned when a game starts: (sims, 5)."""
        return self.open_before[self.games.index(game)].astype(np.float32) @ team.comfort.T.astype(np.float32)


def _sample(weights: np.ndarray, allowed: np.ndarray, u: np.ndarray) -> np.ndarray:
    """One champion per series, proportional to its weight among the allowed ones."""
    masked = weights * allowed
    empty = masked.sum(axis=1) <= 0
    if empty.any():  # nothing they usually play is left: anything goes
        masked[empty] = allowed[empty]
    cumulative = masked.cumsum(axis=1)
    total = cumulative[:, -1]
    target = np.minimum(u * total, np.nextafter(total, np.float32(0)))
    return (cumulative > target[:, None]).argmax(axis=1)


def simulate_series(
    our: Team,
    opponent: Team,
    *,
    games: list[int],
    our_sides: dict[int, str],
    burned: Iterable[int] = (),
    locks: Iterable[Lock] = (),
    intents: Iterable[Intent] = (),
    n_sims: int = 5000,
    seed: int | None = 42,
) -> Simulation:
    """Draft every remaining game of the series, n_sims times."""
    teams = (our, opponent)
    locks, intents = list(locks), list(intents)
    n_champs = our.pick_proba.shape[1]
    rng = np.random.default_rng(seed)
    everyone = np.arange(n_sims)
    proba = [t.pick_proba.astype(np.float32) for t in teams]
    # A team bans what it usually bans, weighted by what it knows the other five to pick
    known = [t.pick_proba if t.known_proba is None else t.known_proba for t in teams]
    target_bans = [
        {
            side: (p * known[1 - t].sum(axis=0)).astype(np.float32)
            for side, p in teams[t].ban_proba.items()
        }
        for t in (OUR, OPPONENT)
    ]

    is_open = np.ones((n_sims, n_champs), dtype=bool)
    is_open[:, list(burned)] = False
    open_before = np.empty((len(games), n_sims, n_champs), dtype=bool)
    picks = np.empty((len(games), n_sims, 2, 5), dtype=np.int64)
    bans = np.empty((len(games), n_sims, 2, 5), dtype=np.int64)

    for g, game in enumerate(games):
        u = rng.random((len(DRAFT_ORDER), n_sims), dtype=np.float32)
        order_key = rng.random((2, n_sims, 5))
        open_before[g] = is_open
        available = is_open.copy()

        locked = [k for k in locks if k.game == game]
        for k in locked:
            available[:, k.champion] = False
        kept = np.ones(n_champs, dtype=bool)
        kept[[k.champion for k in locks if k.game > game and k.action == "pick"]] = False
        may_pick = [kept.copy(), kept]
        may_pick[OUR][[i.champion for i in intents if i.game > game]] = False

        # We do not ban what we mean to play today
        may_ban = [np.ones(n_champs, dtype=bool), np.ones(n_champs, dtype=bool)]
        may_ban[OUR][[i.champion for i in intents if i.game == game]] = False

        # Who picks in which turn is random. Locked players are already served.
        waiting = []
        for t in (OUR, OPPONENT):
            for k in locked:
                if k.team == t and k.action == "pick":
                    picks[g, :, t, k.player] = k.champion
                    order_key[t][:, k.player] = np.inf
            waiting.append(order_key[t].argsort(axis=1))
        turns_left = [5 - sum(k.team == t and k.action == "pick" for k in locked) for t in (OUR, OPPONENT)]
        turn = [0, 0]
        locked_bans = [[k.champion for k in locked if k.team == t and k.action == "ban"] for t in (OUR, OPPONENT)]
        planned = np.full(5, -1)
        for i in intents:
            if i.game == game:
                planned[i.player] = i.champion

        n_bans = [0, 0]
        for step, (side, action) in enumerate(DRAFT_ORDER):
            t = OUR if side == our_sides[game] else OPPONENT
            if action == "ban":
                if locked_bans[t]:
                    bans[g, :, t, n_bans[t]] = locked_bans[t].pop()
                else:
                    choice = _sample(target_bans[t][side], available & may_ban[t], u[step])
                    available[everyone, choice] = False
                    bans[g, :, t, n_bans[t]] = choice
                n_bans[t] += 1
            elif turn[t] < turns_left[t]:
                player = waiting[t][:, turn[t]]
                turn[t] += 1
                choice = _sample(proba[t][player], available & may_pick[t], u[step])
                if t == OUR:
                    wanted = planned[player]
                    choice = np.where((wanted >= 0) & available[everyone, wanted], wanted, choice)
                available[everyone, choice] = False
                picks[g, everyone, t, player] = choice

        is_open[everyone[:, None], picks[g].reshape(n_sims, 10)] = False

    return Simulation(games=games, open_before=open_before, picks=picks, bans=bans)
