"""What scrims add to the model: pseudo-games for our own players. A judgement, not a measurement."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date

import numpy as np

from ember_data.scrims import DEFAULT_COMFORT, Scrim
from ember_model.propensity import EmberPropensityModel

COMFORT_GAMES = 3


def scrim_weights(
    scrims: Iterable[Scrim], champion_index: list[str], *, weight: float, half_life: float, last_game: str
) -> dict[str, np.ndarray]:
    """Official games that each player's scrims are worth, by champion.

    A scrim at comfort 3 is worth ``weight`` games, and a fifth of the scale more or less per
    point. It halves every ``half_life`` days, counted back from the newest scrim or official
    game, whichever is later. Official games keep the weight they were tuned with.
    """
    scrims = list(scrims)
    if not scrims or weight <= 0:
        return {}
    index_of = {c: i for i, c in enumerate(champion_index)}
    newest = max(last_game[:10], *(s.played_on for s in scrims))
    out: dict[str, np.ndarray] = defaultdict(lambda: np.zeros(len(champion_index)))
    for s in scrims:
        if s.champion in index_of:
            age = (date.fromisoformat(newest) - date.fromisoformat(s.played_on)).days
            out[s.player_id][index_of[s.champion]] += weight * s.comfort / DEFAULT_COMFORT * 0.5 ** (age / half_life)
    return dict(out)


def with_scrims(model: EmberPropensityModel, scrims: Iterable[Scrim], *, weight: float, last_game: str):
    """The same model with the scrims counted in. The original is left alone."""
    return model.with_pseudo_games(
        scrim_weights(scrims, model.champion_index, weight=weight, half_life=model.half_life, last_game=last_game)
    )


def comfortable_scrims(scrims: Iterable[Scrim]) -> Counter[tuple[str, str]]:
    """Scrims that help make a champion a comfort pick, by (player, champion).

    One rated 1 or 2 is the coach saying it is not.
    """
    return Counter((s.player_id, s.champion) for s in scrims if s.comfort >= DEFAULT_COMFORT)


def scrim_note(
    player_id: str, scrims: Iterable[Scrim], official_games: dict[str, int], unavailable: set[str]
) -> tuple[str, str] | None:
    """The best thing we have that nobody outside has seen."""
    mine = [s for s in scrims if s.player_id == player_id and s.champion not in unavailable]
    ready = comfortable_scrims(mine)
    hidden = [
        (n, champ) for (_, champ), n in ready.items() if n >= COMFORT_GAMES and official_games.get(champ, 0) == 0
    ]
    if not hidden:
        return None
    _, champ = max(hidden)
    rows = [s for s in mine if s.champion == champ]
    return (
        f"{champ} is ready in scrims, never shown on stage",
        f"{sum(s.won for s in rows)} of {len(rows)} scrims won, comfort {sum(s.comfort for s in rows) / len(rows):.1f} "
        "of 5 on average. Your scrims, not validated.",
    )
