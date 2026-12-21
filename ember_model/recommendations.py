"""Save, burn and ban plan for each game left, with the numbers behind every line.

Only comfort champions are planned. The rest are picks we would rather not need.

- Burn: a champion we like that will hardly be there later. Use it early.
- Save: a champion we like with the best odds of still being playable late.
- Ban: what an opposing player is likeliest to pick in that very game.

"Playable" counts both ways to lose a champion: picked by them in an earlier game, or
banned by them in the game we kept it for.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ember_model.series_sim import OPPONENT, OUR, Intent, Lock, Simulation, Team, simulate_series

CANDIDATES = 5  # per player
MIN_SHARE = 0.03  # of a player's usual picks
PICKS_PER_GAME = 2
BANS_PER_GAME = 2


@dataclass(frozen=True)
class Recommendation:
    type: str  # "burn", "save" or "ban"
    game: int
    champion: int
    player: int  # slot: ours for burn and save, theirs for ban
    reason: str
    detail: str


@dataclass(frozen=True)
class PlanEffect:
    """Share of our picks that are comfort champions, by game left: (with plan, without)."""

    by_game: dict[int, tuple[float, float]]

    @property
    def with_plan(self) -> float:
        return float(np.mean([w for w, _ in self.by_game.values()]))

    @property
    def without_plan(self) -> float:
        return float(np.mean([wo for _, wo in self.by_game.values()]))


def playable_if_we_wait(sim: Simulation, champion: int, game: int) -> tuple[float, int]:
    """How often they leave us a champion until a game, and in how many series we had not used it."""
    g = sim.games.index(game)
    unused = ~(sim.picks[:g, :, OUR] == champion).any(axis=(0, 2))
    banned = (sim.bans[g, :, OPPONENT] == champion).any(axis=1)
    n = int(unused.sum())
    return (float((sim.open_before[g][:, champion] & ~banned & unused).sum() / n) if n else 0.0), n


def _schedule(sim: Simulation, our: Team, locks: list[Lock]) -> list[tuple[str, int, int, int]]:
    """Assign champions to games: (type, game, player, champion)."""
    first, last = sim.games[0], sim.games[-1]
    reserved = {k.champion for k in locks}
    share = our.pick_proba * sim.open_before[0][0]
    share = share / share.sum(axis=1, keepdims=True)

    options = [
        (player, int(champ), float(share[player, champ]), playable_if_we_wait(sim, int(champ), last)[0])
        for player in range(5)
        for champ in (share[player] * our.comfort[player]).argsort()[::-1][:CANDIDATES]
        if our.comfort[player, champ] and share[player, champ] >= MIN_SHARE and champ not in reserved
    ]
    middle = float(np.median([o[3] for o in options])) if options else 0.0
    durable = sorted((o for o in options if o[3] >= middle), key=lambda o: -o[2] * o[3])
    fragile = sorted((o for o in options if o[3] < middle), key=lambda o: -o[2] * (1 - o[3]))

    # Two saves for the last game, one for the game before when the series is long enough
    saves = [last, last] + ([last - 1] if last - first >= 3 else [])
    burns = [g for g in range(first, last) for _ in range(PICKS_PER_GAME - saves.count(g))]
    busy = {(k.game, k.player) for k in locks if k.team == OUR and k.action == "pick"}
    used: set[int] = set()
    plan = []
    for kind, slots, ranked in (("save", saves, durable), ("burn", burns, fragile)):
        for player, champ, _, _ in ranked:
            game = next((g for g in slots if (g, player) not in busy), None)
            if champ in used or game is None:
                continue
            slots.remove(game)
            busy.add((game, player))
            used.add(champ)
            plan.append((kind, game, player, champ))
    return plan


def recommend(
    sim: Simulation,
    our: Team,
    opponent: Team,
    champions: list[str],
    names: tuple[list[str], list[str]],
    *,
    our_sides: dict[int, str],
    burned: set[int],
    locks: list[Lock],
    seed: int | None,
) -> tuple[list[Recommendation], PlanEffect]:
    first, last = sim.games[0], sim.games[-1]
    n_sims = sim.picks.shape[1]
    plan = _schedule(sim, our, locks)
    planned = simulate_series(
        our, opponent, games=sim.games, our_sides=our_sides, burned=burned, locks=locks,
        intents=[Intent(game, player, champ) for _, game, player, champ in plan], n_sims=n_sims, seed=seed,
    )

    out = []
    for kind, game, player, champ in plan:
        g = sim.games.index(game)
        name = names[OUR][player]
        got = (planned.picks[g, :, OUR, player] == champ).mean()
        later, unused = playable_if_we_wait(sim, champ, last)
        detail = f"{name} gets {champions[champ]} in game {game} in {got:.0%} of {n_sims:,} simulated series."
        if first == last:
            reason = f"{got:.0%} to get it in this draft"
        elif kind == "burn":
            reason = f"{got:.0%} to get it here, {later:.0%} if we wait for game {last}"
            detail += f" The game {last} figure comes from the {unused:,} series where we had not used it."
        else:
            before = sim.comfort_rate(our, OUR, game)[player]
            after = planned.comfort_rate(our, OUR, game)[player]
            reason = f"{got:.0%} to still get it here"
            if round(after * 100) > round(before * 100):
                reason += f". {name} on a comfort pick: {before:.0%} to {after:.0%}"
            detail += (
                f" Without a plan, {name} is on a comfort champion in game {game} in {before:.0%} of series. "
                "Lost when they pick it earlier or ban it here."
            )
        out.append(Recommendation(kind, game, champ, player, reason, detail))

    for g, game in enumerate(sim.games):
        ours_here = {c for _, at, _, c in plan if at == game} | {k.champion for k in locks if k.game == game}
        found = []
        for player in range(5):
            if any(k.game == game and k.team == OPPONENT and k.player == player for k in locks):
                continue
            rate = np.bincount(sim.picks[g, :, OPPONENT, player], minlength=len(champions)) / n_sims
            ranked = [int(c) for c in rate.argsort()[::-1] if c not in ours_here][:2]
            found.append((float(rate[ranked[0]]), player, *ranked))
        chosen: set[int] = set()
        for rate, player, champ, following in sorted(found, reverse=True):
            if len(chosen) == BANS_PER_GAME:
                break
            if champ in chosen:
                continue
            chosen.add(champ)
            who = names[OPPONENT][player]
            out.append(Recommendation(
                "ban", game, champ, player,
                f"{who}'s likeliest pick, {rate:.0%}. Then {champions[following]}",
                f"From {n_sims:,} simulated series. {champions[champ]} is still open in game {game} in "
                f"{sim.open_before[g][:, champ].mean():.0%} of them.",
            ))

    def comfort(s: Simulation, game: int) -> float:
        return float(s.comfort_rate(our, OUR, game).mean())

    return out, PlanEffect({game: (comfort(planned, game), comfort(sim, game)) for game in sim.games})
