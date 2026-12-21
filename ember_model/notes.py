"""Margin notes: the least expected true thing about a player's likely picks.

Every note is a count taken from the player's own games, or a before/after of the
model's own probability. Nothing is said when nothing stands out.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Any

import numpy as np

MAX_CHANCE = 0.05  # how rarely a pattern may happen by luck and still be noted
MIN_GAMES = 5  # games on a champion before its side or timing means anything
RECENT_SERIES = 5
DORMANT_GAMES = 20
RECENT_TEAM_GAMES = 10
MIN_BURNED_SHARE = 0.05  # a burned champion below this was not going to be picked anyway


def build_player_histories(rosters: list[dict], games: dict[str, dict]) -> dict[str, list[dict[str, Any]]]:
    """Each player's games, oldest first."""
    histories: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rosters:
        game = games.get(r["game_id"])
        if game and r["character_name"]:
            histories[r["player_id"]].append({
                "started_at": game["started_at"],
                "series_id": game["series_id"],
                "game_number": int(game["game_number"]),
                "side": r["side"],
                "champion": r["character_name"],
                "won": game["winner_team_id"] == r["team_id"],
            })
    for history in histories.values():
        history.sort(key=lambda g: g["started_at"])
    return dict(histories)


def build_bans_against(drafts: list[dict], games: dict[str, dict]) -> dict[str, list[set[str]]]:
    """For each team, the champions its opponent banned in each game, oldest first."""
    bans: dict[tuple[str, str], set[str]] = defaultdict(set)
    teams: dict[str, set[str]] = defaultdict(set)
    for d in drafts:
        if d["game_id"] in games:
            teams[d["game_id"]].add(d["team_id"])
            if d["action"] == "ban":
                bans[d["game_id"], d["team_id"]].add(d["champion"])
    against: dict[str, list[set[str]]] = defaultdict(list)
    for gid in sorted(teams, key=lambda g: games[g]["started_at"]):
        for team in teams[gid]:
            against[team].append(set().union(*(bans[gid, other] for other in teams[gid] - {team})))
    return dict(against)


def _at_least(k: int, n: int, p: float) -> float:
    """Chance of k or more successes in n tries."""
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k, n + 1))


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def burn_note(
    champion_index: list[str], before: np.ndarray, after: np.ndarray, burned: set[int]
) -> tuple[str, str] | None:
    """What a burn did to the player's next pick, if it took away something they would play."""
    gone = sorted((i for i in burned if before[i] >= MIN_BURNED_SHARE), key=lambda i: -before[i])
    if not gone or after.max() <= 0:
        return None
    riser = int(np.argmax(after - before))
    old, new = f"{before[riser]:.0%}", f"{after[riser]:.0%}"
    if old == new:
        return None
    names = _join([champion_index[i] for i in gone])
    lost = ", ".join(f"{champion_index[i]} {before[i]:.1%}" for i in gone)
    return (
        f"{names} gone: {champion_index[riser]} rises from {old} to {new}",
        f"Model chance before any burn: {lost}. Counts every champion burned in this series.",
    )


def pattern_note(
    history: list[dict[str, Any]],
    likely: list[str],
    unavailable: set[str],
    bans_against: list[set[str]],
    pulse: dict[str, Any] | None = None,
) -> tuple[str, str] | None:
    """The pattern least likely to be luck, among the likely picks and the dropped ones."""
    if not history:
        return None
    found: list[tuple[float, str, str]] = []
    meta: list[tuple[float, str, str]] = []  # true of everyone in the role, so the player's own patterns go first
    streaks: list[tuple[float, str, str]] = []  # worth saying even when they are not a surprise
    moved = {c["champion"]: c for c in pulse["changes"]} if pulse else {}
    total = len(history)
    played = Counter(g["champion"] for g in history)

    series: dict[str, set[str]] = {}
    for g in history:
        series.setdefault(g["series_id"], set()).add(g["champion"])
    champions_by_series = list(series.values())
    recent, earlier = champions_by_series[-RECENT_SERIES:], champions_by_series[:-RECENT_SERIES]

    for champ in likely:
        if champ in moved:
            c = moved[champ]
            meta.append((
                c["chance"],
                f"{champ} in {c['rate']:.0%} of games on patch {pulse['patch']}, {c['previous_rate']:.0%} before",
                f"Across all teams: {c['picks']} of {pulse['games']} games, picked by {c['teams']} teams. "
                f"{c['previous_picks']} of {pulse['previous_games']} on the patches before.",
            ))

        rows = [g for g in history if g["champion"] == champ]
        n = len(rows)
        if n >= MIN_GAMES:
            for side, other in (("red", "blue"), ("blue", "red")):
                on_other = sum(g["side"] == other for g in history)
                if all(g["side"] == other for g in rows) and on_other < total:
                    found.append((
                        (on_other / total) ** n,
                        f"Never played {champ} on {side} side",
                        f"All {n} {champ} games were on {other} side. {total - on_other} of their {total} games "
                        f"were on {side} side.",
                    ))
            late = sum(g["game_number"] >= 3 for g in history)
            if all(g["game_number"] >= 3 for g in rows):
                found.append((
                    (late / total) ** n,
                    f"Keeps {champ} for game 3 or later, {n} times out of {n}",
                    f"{late} of their {total} games were game 3 or later.",
                ))

            wins, all_wins = sum(g["won"] for g in rows), sum(g["won"] for g in history)
            if n < total:
                rest = (all_wins - wins) / (total - n)
                worse = wins / n < rest
                found.append((
                    _at_least(n - wins, n, 1 - rest) if worse else _at_least(wins, n, rest),
                    f"{'Only won' if worse and wins else 'Won'} {wins or 'none'} of {n} on {champ}, "
                    f"{rest:.0%} on everything else",
                    f"{all_wins - wins} of their other {total - n} games were won.",
                ))

        k = sum(champ in s for s in recent)
        if len(recent) == RECENT_SERIES and k >= 3 and earlier:
            before = sum(champ in s for s in earlier)
            rate = (before + 1) / (len(earlier) + 2)
            share = f"{k} of their last" if k < RECENT_SERIES else "each of their last"
            streaks.append((
                _at_least(k, RECENT_SERIES, rate),
                f"{champ} in {share} {RECENT_SERIES} series",
                f"Before that, {before} of {len(earlier)} series.",
            ))

        last, older = bans_against[-RECENT_TEAM_GAMES:], bans_against[:-RECENT_TEAM_GAMES]
        k = sum(champ in b for b in last)
        if n and older and k >= 4:
            before = sum(champ in b for b in older)
            found.append((
                _at_least(k, len(last), (before + 1) / (len(older) + 2)),
                f"{champ} banned against them in {k} of the last {len(last)} games",
                f"Team games. Before that, {before} of {len(older)}.",
            ))

    if total >= 2 * DORMANT_GAMES:
        recent_picks = {g["champion"] for g in history[-DORMANT_GAMES:]}
        for champ, n in played.items():
            if n >= MIN_GAMES and champ not in recent_picks and champ not in unavailable:
                found.append((
                    (1 - n / (total - DORMANT_GAMES)) ** DORMANT_GAMES,
                    f"No {champ} in their last {DORMANT_GAMES} games, after {n} before",
                    f"{n} of their first {total - DORMANT_GAMES} games were on {champ}.",
                ))

    found = [f for f in found + streaks if f[0] < MAX_CHANCE] or meta or streaks
    return min(found)[1:] if found else None
