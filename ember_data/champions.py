"""Map GRID champion names to Riot Data Dragon champion IDs.

Fetches versions.json + champion.json from ddragon at runtime.
Caches the mapping in ~/.ember_cache/champion_map.json.
Reports any GRID names that don't map.
"""

from __future__ import annotations

import json
import logging
from itertools import permutations
from typing import Any

import httpx

from ember_data.config import CHAMPION_MAP_JSON, ROLES, ensure_cache_dir

logger = logging.getLogger(__name__)

DDRAGON_VERSIONS_URL = "https://ddragon.leagueoflegends.com/api/versions.json"
DDRAGON_CHAMPION_URL = "https://ddragon.leagueoflegends.com/cdn/{version}/data/en_US/champion.json"

# Manual overrides for GRID names that differ from Data Dragon names
_NAME_OVERRIDES: dict[str, str] = {
    "Nunu & Willump": "Nunu",
    "Wukong": "MonkeyKing",
    "Renata Glasc": "Renata",
    "K'Sante": "KSante",
}


def load_champion_catalog(*, force: bool = False) -> dict[str, Any]:
    """Return the Data Dragon catalog, from disk cache when possible.

    Shape: ``{"version": str, "champions": {display_name: key}, "tags": {key: [str, ...]}}``.
    The key builds icon URLs:
        https://ddragon.leagueoflegends.com/cdn/{version}/img/champion/{key}.png

    Caches written before tags were stored are refreshed once. If Data Dragon is
    unreachable, whatever is on disk is used (empty catalog as a last resort).
    """
    cache_path = ensure_cache_dir() / CHAMPION_MAP_JSON
    cached: dict[str, Any] = {}
    if cache_path.exists():
        with open(cache_path, encoding="utf-8") as f:
            cached = json.load(f)
        if not force and "tags" in cached:
            return cached

    try:
        versions = httpx.get(DDRAGON_VERSIONS_URL, timeout=10).raise_for_status().json()
        latest = versions[0]
        logger.info("Using Data Dragon version %s", latest)

        response = httpx.get(DDRAGON_CHAMPION_URL.format(version=latest), timeout=15)
        champ_data = response.raise_for_status().json()["data"]
        catalog = {
            "version": latest,
            "champions": {info["name"]: key for key, info in champ_data.items()},
            "tags": {key: info.get("tags", []) for key, info in champ_data.items()},
        }
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(catalog, f, indent=2)
        return catalog
    except (httpx.HTTPError, KeyError, IndexError, ValueError):
        logger.warning("Failed to fetch Data Dragon champion data", exc_info=True)
        return {"version": "", "champions": {}, "tags": {}, **cached}


def build_grid_to_ddragon_map(
    grid_names: set[str],
    *,
    force_fetch: bool = False,
) -> tuple[dict[str, str], list[str]]:
    """Map GRID champion names to Data Dragon keys.

    Returns:
        (mapping, unmapped) where mapping is {grid_name: ddragon_key}
        and unmapped is a list of GRID names that couldn't be mapped.
    """
    ddragon = load_champion_catalog(force=force_fetch)["champions"]

    mapping: dict[str, str] = {}
    unmapped: list[str] = []

    for name in sorted(grid_names):
        # Direct match
        if name in ddragon:
            mapping[name] = ddragon[name]
            continue

        # Try override
        override = _NAME_OVERRIDES.get(name)
        if override and override in ddragon:
            mapping[name] = ddragon[override]
            continue
        if override:
            # Override key might be the ddragon key directly
            mapping[name] = override
            continue

        # Try case-insensitive match
        lower_map = {k.lower(): v for k, v in ddragon.items()}
        if name.lower() in lower_map:
            mapping[name] = lower_map[name.lower()]
            continue

        # Try removing spaces/apostrophes
        normalized = name.replace(" ", "").replace("'", "")
        if normalized in ddragon:
            mapping[name] = ddragon[normalized]
            continue

        unmapped.append(name)

    if unmapped:
        logger.warning("Unmapped GRID champion names: %s", unmapped)

    return mapping, unmapped


# ---------------------------------------------------------------------------
# Champion role mapping (canonical primary role for LoL champions)
# ---------------------------------------------------------------------------
# This is a best-effort mapping. Players sometimes play off-role but we use
# the most common competitive role for each champion.
# Key = Data Dragon key (or GRID name), Value = role string.

_ROLE_BY_CHAMPION: dict[str, str] = {
    # Top laners
    "Aatrox": "top", "Ambessa": "top", "Aurora": "top", "Camille": "top",
    "ChoGath": "top", "Darius": "top", "DrMundo": "top", "Fiora": "top",
    "Gangplank": "top", "Gnar": "top", "Gragas": "top", "Gwen": "top",
    "Illaoi": "top", "Irelia": "top", "Jax": "top", "Jayce": "top",
    "Kennen": "top", "Kled": "top", "KSante": "top", "Malphite": "top",
    "Mordekaiser": "top", "Nasus": "top", "Olaf": "top", "Ornn": "top",
    "Pantheon": "top", "Quinn": "top", "Renekton": "top", "Riven": "top",
    "Rumble": "top", "Sett": "top", "Shen": "top", "Singed": "top",
    "Sion": "top", "Teemo": "top", "Trundle": "top", "Tryndamere": "top",
    "Urgot": "top", "Volibear": "top", "Yorick": "top",
    # Junglers
    "Amumu": "jungle", "BelVeth": "jungle", "Briar": "jungle",
    "Diana": "jungle", "Elise": "jungle", "Evelynn": "jungle",
    "Fiddlesticks": "jungle", "Graves": "jungle", "Hecarim": "jungle",
    "Ivern": "jungle", "JarvanIV": "jungle", "Kayn": "jungle",
    "Khazix": "jungle", "KogMaw": "jungle", "LeeSin": "jungle", "Lillia": "jungle",
    "Maokai": "jungle", "MasterYi": "jungle", "Nidalee": "jungle",
    "Nocturne": "jungle", "Nunu": "jungle", "Poppy": "jungle",
    "RekSai": "jungle", "Rengar": "jungle", "Sejuani": "jungle",
    "Shaco": "jungle", "Shyvana": "jungle", "Skarner": "jungle",
    "Taliyah": "jungle", "Udyr": "jungle", "Vi": "jungle",
    "Viego": "jungle", "Warwick": "jungle", "MonkeyKing": "jungle",
    "XinZhao": "jungle", "Zac": "jungle", "Zyra": "jungle",
    # Mid laners
    "Ahri": "mid", "Akali": "mid", "Akshan": "mid", "Anivia": "mid",
    "Annie": "mid", "AurelionSol": "mid", "Azir": "mid", "Cassiopeia": "mid",
    "Corki": "mid", "Ekko": "mid", "Fizz": "mid", "Galio": "mid",
    "Hwei": "mid", "Kassadin": "mid", "Katarina": "mid",
    "LeBlanc": "mid", "Lissandra": "mid", "Lux": "mid", "Malzahar": "mid",
    "Naafiri": "mid", "Neeko": "mid", "Orianna": "mid", "Qiyana": "mid",
    "Ryze": "mid", "Smolder": "mid", "Sylas": "mid", "Syndra": "mid",
    "Talon": "mid", "TwistedFate": "mid", "Veigar": "mid", "Vex": "mid",
    "Viktor": "mid", "Vladmir": "mid", "Vladimir": "mid", "Xerath": "mid",
    "Yasuo": "mid", "Yone": "mid", "Zed": "mid", "Zoe": "mid",
    "Ziggs": "mid",
    # Bot (ADC)
    "Aphelios": "bot", "Ashe": "bot", "Caitlyn": "bot", "Draven": "bot",
    "Ezreal": "bot", "Jhin": "bot", "Jinx": "bot", "KaiSa": "bot",
    "Kalista": "bot", "Lucian": "bot", "MissFortune": "bot",
    "Samira": "bot", "Sivir": "bot", "Tristana": "bot", "Twitch": "bot",
    "Varus": "bot", "Vayne": "bot", "Xayah": "bot", "Zeri": "bot",
    # Support
    "Alistar": "support", "Bard": "support", "Blitzcrank": "support",
    "Braum": "support", "Janna": "support", "Karma": "support",
    "Leona": "support", "Lulu": "support", "Milio": "support",
    "Morgana": "support", "Nami": "support", "Nautilus": "support",
    "Pyke": "support", "Rakan": "support", "Rell": "support",
    "Renata": "support", "Senna": "support", "Seraphine": "support",
    "Sona": "support", "Soraka": "support", "Tahm Kench": "support",
    "TahmKench": "support", "Taric": "support", "Thresh": "support",
    "Yuumi": "support", "Zilean": "support",
}


def get_champion_role(champion_name: str, ddragon_key: str | None = None) -> str:
    """Return the canonical role for a champion, or 'unknown'."""
    # Try ddragon key first, then grid name
    for name in [ddragon_key, champion_name]:
        if name and name in _ROLE_BY_CHAMPION:
            return _ROLE_BY_CHAMPION[name]
    # Try normalized
    normalized = champion_name.replace(" ", "").replace("'", "")
    if normalized in _ROLE_BY_CHAMPION:
        return _ROLE_BY_CHAMPION[normalized]
    return "unknown"


def infer_player_roles(
    rosters: list[dict],
    games: dict[str, dict],
    grid_to_ddragon: dict[str, str] | None = None,
) -> dict[str, str]:
    """Infer each player's primary role from their most-played champion roles.

    Returns {player_id: role} where role is top/jungle/mid/bot/support/unknown.
    """
    from collections import Counter, defaultdict

    player_roles: dict[str, Counter] = defaultdict(Counter)
    for r in rosters:
        if r["game_id"] not in games:
            continue
        champ = r["character_name"]
        ddragon_key = (grid_to_ddragon or {}).get(champ)
        role = get_champion_role(champ, ddragon_key)
        if role != "unknown":
            player_roles[r["player_id"]][role] += 1

    result: dict[str, str] = {}
    for pid, counts in player_roles.items():
        if counts:
            result[pid] = counts.most_common(1)[0][0]
        else:
            result[pid] = "unknown"

    return result


def resolve_lineup_roles(champions_by_player: dict[str, dict[str, int]]) -> dict[str, str]:
    """Give each of the five players in a lineup a distinct role.

    Per-player inference can hand two teammates the same role (flex picks). Here the
    assignment maximises the number of games explained across the whole lineup.

    Args:
        champions_by_player: {player_id: {champion_name: games}}.

    Returns:
        {player_id: role}, or an empty dict unless there are exactly five players.
    """
    if len(champions_by_player) != len(ROLES):
        return {}
    games_in_role: dict[str, dict[str, int]] = {}
    for pid, champs in champions_by_player.items():
        counts = dict.fromkeys(ROLES, 0)
        for champ, n in champs.items():
            role = get_champion_role(champ)
            if role in counts:
                counts[role] += n
        games_in_role[pid] = counts

    pids = list(champions_by_player)
    best = max(
        permutations(ROLES),
        key=lambda roles: sum(games_in_role[p][r] for p, r in zip(pids, roles, strict=True)),
    )
    return dict(zip(pids, best, strict=True))
