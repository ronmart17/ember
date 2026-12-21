"""Synthetic (demo) data generator.

Generates 8 fictional teams, 5 players each with distinct champion pools,
~60 Bo3/Bo5 series respecting Fearless constraints, realistic champion
frequencies.  Uses real champion names (allowed by CLAUDE.md) but fictional
team/player names.

Output shapes match the real data so the API doesn't branch.
"""

from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta
from typing import Any

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# 8 fictional teams
_TEAMS = [
    ("SYN-T01", "Phoenix Rising"),
    ("SYN-T02", "Dire Wolves"),
    ("SYN-T03", "Storm Surge"),
    ("SYN-T04", "Iron Vanguard"),
    ("SYN-T05", "Neon Drift"),
    ("SYN-T06", "Shadow Pact"),
    ("SYN-T07", "Crimson Tide"),
    ("SYN-T08", "Lunar Eclipse"),
]

# 5 players per team, each with a role and a pool bias
# (player_id, name, role, deep_pool: bool)
_PLAYERS: dict[str, list[tuple[str, str, str, bool]]] = {
    "SYN-T01": [
        ("SYN-P01", "Blaze", "top", True),
        ("SYN-P02", "Frostbite", "jungle", True),
        ("SYN-P03", "Arclight", "mid", True),
        ("SYN-P04", "Quickdraw", "bot", False),
        ("SYN-P05", "Bulwark", "support", True),
    ],
    "SYN-T02": [
        ("SYN-P06", "Ironclad", "top", False),
        ("SYN-P07", "Tempest", "jungle", True),
        ("SYN-P08", "Cipher", "mid", True),
        ("SYN-P09", "Havoc", "bot", True),
        ("SYN-P10", "Aegis", "support", False),
    ],
    "SYN-T03": [
        ("SYN-P11", "Titan", "top", True),
        ("SYN-P12", "Venom", "jungle", False),
        ("SYN-P13", "Eclipse", "mid", True),
        ("SYN-P14", "Reaper", "bot", True),
        ("SYN-P15", "Oracle", "support", True),
    ],
    "SYN-T04": [
        ("SYN-P16", "Bastion", "top", True),
        ("SYN-P17", "Wraith", "jungle", True),
        ("SYN-P18", "Nova", "mid", False),
        ("SYN-P19", "Surge", "bot", True),
        ("SYN-P20", "Sentinel", "support", True),
    ],
    "SYN-T05": [
        ("SYN-P21", "Flux", "top", False),
        ("SYN-P22", "Phantom", "jungle", True),
        ("SYN-P23", "Prism", "mid", True),
        ("SYN-P24", "Bolt", "bot", True),
        ("SYN-P25", "Halo", "support", False),
    ],
    "SYN-T06": [
        ("SYN-P26", "Dusk", "top", True),
        ("SYN-P27", "Shade", "jungle", True),
        ("SYN-P28", "Mirage", "mid", True),
        ("SYN-P29", "Sniper", "bot", False),
        ("SYN-P30", "Ward", "support", True),
    ],
    "SYN-T07": [
        ("SYN-P31", "Ember", "top", True),
        ("SYN-P32", "Stalker", "jungle", False),
        ("SYN-P33", "Spark", "mid", True),
        ("SYN-P34", "Arrow", "bot", True),
        ("SYN-P35", "Shield", "support", True),
    ],
    "SYN-T08": [
        ("SYN-P36", "Comet", "top", True),
        ("SYN-P37", "Fang", "jungle", True),
        ("SYN-P38", "Void", "mid", True),
        ("SYN-P39", "Ace", "bot", True),
        ("SYN-P40", "Nexus", "support", False),
    ],
}

# Champion pools by role (real champion names, ordered roughly by meta frequency)
_POOL_BY_ROLE: dict[str, list[str]] = {
    "top": [
        "Aatrox", "K'Sante", "Jax", "Rumble", "Renekton", "Gnar",
        "Jayce", "Gragas", "Camille", "Ambessa", "Ornn", "Sion",
        "Gwen", "Kennen", "Fiora", "Sett", "Mordekaiser", "Urgot",
        "Gangplank", "Malphite", "Irelia", "Volibear",
    ],
    "jungle": [
        "Sejuani", "Skarner", "Viego", "Lee Sin", "Nidalee",
        "Maokai", "Rek'Sai", "Vi", "Elise", "Graves",
        "Jarvan IV", "Poppy", "Lillia", "Diana", "Ivern",
        "Nocturne", "Hecarim", "Xin Zhao", "Udyr", "Zac",
    ],
    "mid": [
        "Ahri", "Syndra", "Orianna", "Azir", "Corki",
        "Yone", "Sylas", "LeBlanc", "Viktor", "Aurora",
        "Hwei", "Galio", "Taliyah", "Akali", "Neeko",
        "Ryze", "Twisted Fate", "Zoe", "Lissandra", "Vex",
        "Smolder", "Kassadin",
    ],
    "bot": [
        "Kai'Sa", "Jinx", "Varus", "Jhin", "Ezreal",
        "Xayah", "Aphelios", "Kalista", "Ashe", "Lucian",
        "Draven", "Miss Fortune", "Tristana", "Caitlyn", "Zeri",
        "Sivir", "Samira",
    ],
    "support": [
        "Nautilus", "Thresh", "Rell", "Alistar", "Rakan",
        "Leona", "Braum", "Lulu", "Renata Glasc", "Milio",
        "Karma", "Pyke", "Bard", "Tahm Kench", "Janna",
        "Senna", "Nami", "Soraka",
    ],
}

# Top meta bans (not role-specific)
_META_BANS = [
    "Aatrox", "Ahri", "K'Sante", "Skarner", "Syndra",
    "Kai'Sa", "Rell", "Viego", "Ambessa", "Rumble",
    "Azir", "Sejuani", "Corki", "Yone", "Aurora",
]


def _deterministic_seed(label: str) -> int:
    return int(hashlib.md5(label.encode()).hexdigest()[:8], 16)


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------

def generate_synthetic_data(*, seed: int = 42) -> dict[str, Any]:
    """Generate a full synthetic dataset.

    Returns a dict with the same keys the cache loader expects:
        teams, players, characters, games, rosters, drafts,
        pools, tendencies, fearless_effect
    """
    rng = random.Random(seed)

    # Build team/player/character records
    teams_out = []
    players_out = []
    all_characters: set[str] = set()

    for tid, tname in _TEAMS:
        teams_out.append({
            "team_id": tid,
            "name": tname,
            "other_names": "",
            "series_count": "0",
            "events": "Demo League - Season 1",
            "first_seen": "2026-01-15T18:00:00Z",
            "last_seen": "2026-11-01T18:00:00Z",
            "title": "lol",
        })

        for pid, pname, _role, _deep in _PLAYERS[tid]:
            players_out.append({
                "player_id": pid,
                "name": pname,
                "other_names": "",
                "latest_team_id": tid,
                "latest_team_name": tname,
                "team_ids": tid,
                "series_count": "0",
                "first_seen": "2026-01-15T18:00:00Z",
                "last_seen": "2026-11-01T18:00:00Z",
                "title": "lol",
            })

    for pool in _POOL_BY_ROLE.values():
        all_characters.update(pool)

    characters_out = [
        {"character_id": f"SYN-C-{name}", "name": name, "games_played": "0", "title": "lol"}
        for name in sorted(all_characters)
    ]

    # ---- Generate ~60 series ----
    team_ids = [t[0] for t in _TEAMS]
    round_robin: list[tuple[str, str]] = []
    for t1_idx in range(len(team_ids)):
        for t2_idx in range(t1_idx + 1, len(team_ids)):
            round_robin.append((team_ids[t1_idx], team_ids[t2_idx]))
    # C(8,2) = 28 matchups per round. Two rounds (56) + 4 extras = 60.
    rng.shuffle(round_robin)
    second_round = list(round_robin)
    rng.shuffle(second_round)
    matchups = round_robin + second_round + round_robin[:4]
    matchups = matchups[:60]

    games_out: dict[str, dict] = {}
    rosters_out: list[dict] = []
    drafts_out: list[dict] = []

    base_date = datetime(2026, 1, 15, 18, 0, 0)
    for matchup_idx, (t1, t2) in enumerate(matchups):
        series_id = f"SYN-S{matchup_idx + 1:03d}"
        is_bo5 = rng.random() < 0.3  # 30% Bo5
        wins_needed = 3 if is_bo5 else 2

        t1_wins = 0
        t2_wins = 0
        burned_champions: set[str] = set()  # Fearless!
        game_number = 0
        series_date = base_date + timedelta(days=matchup_idx * 2 + rng.randint(0, 1))

        while t1_wins < wins_needed and t2_wins < wins_needed:
            game_number += 1
            game_id = f"SYN-G-{series_id}-{game_number}"

            # Decide sides: alternate, t1 starts blue
            if game_number % 2 == 1:
                blue_tid, red_tid = t1, t2
            else:
                blue_tid, red_tid = t2, t1

            # Build draft for this game
            game_draft, game_rosters, picked_champs = _generate_game_draft(
                rng, series_id, game_id, game_number,
                blue_tid, red_tid, burned_champions,
            )
            drafts_out.extend(game_draft)
            burned_champions.update(picked_champs)

            # Winner
            winner = blue_tid if rng.random() < 0.52 else red_tid  # slight blue side advantage
            if winner == t1:
                t1_wins += 1
            else:
                t2_wins += 1

            started = series_date + timedelta(minutes=(game_number - 1) * 40)
            patch = f"{started:%y}.{started.month}"  # one fictional patch a month

            t1_name = dict(_TEAMS)[t1]
            t2_name = dict(_TEAMS)[t2]
            t1_side = "blue" if blue_tid == t1 else "red"
            t2_side = "blue" if blue_tid == t2 else "red"

            games_out[game_id] = {
                "title": "lol",
                "series_id": series_id,
                "game_id": game_id,
                "game_number": str(game_number),
                "map": "Summoner's Rift",
                "patch": patch,
                "started_at": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "finished": "true",
                "winner_team_id": winner,
                "team1_id": t1,
                "team1_name": t1_name,
                "team1_side": t1_side,
                "team1_score": str(t1_wins),
                "team2_id": t2,
                "team2_name": t2_name,
                "team2_side": t2_side,
                "team2_score": str(t2_wins),
                "session": "1",
                "session_valid": "True",
            }

            # Rosters
            for roster_entry in game_rosters:
                roster_entry["started_at"] = started.strftime("%Y-%m-%dT%H:%M:%SZ")
                rosters_out.append(roster_entry)

    # Update counts
    for t in teams_out:
        tid = t["team_id"]
        team_games = [g for g in games_out.values() if tid in (g["team1_id"], g["team2_id"])]
        t["series_count"] = str(len({g["series_id"] for g in team_games}))
        t["first_seen"] = min(g["started_at"] for g in team_games)
        t["last_seen"] = max(g["started_at"] for g in team_games)

    # Compute pools / tendencies / fearless from the generated data
    from ember_data.pools import compute_fearless_effect, compute_player_pools, compute_team_tendencies

    pools = compute_player_pools(rosters_out, games_out)
    # Add roles
    for pid, pool in pools.items():
        for _tid, plist in _PLAYERS.items():
            for p in plist:
                if p[0] == pid:
                    pool["role"] = p[2]

    all_tendencies = {}
    for tid, _tname in _TEAMS:
        all_tendencies[tid] = compute_team_tendencies(drafts_out, games_out, {tid})

    fearless = compute_fearless_effect(drafts_out, games_out)

    return {
        "teams": teams_out,
        "players": players_out,
        "characters": characters_out,
        "games": games_out,
        "rosters": rosters_out,
        "drafts": drafts_out,
        "pools": pools,
        "tendencies": all_tendencies,
        "fearless_effect": fearless,
    }


def _generate_game_draft(
    rng: random.Random,
    series_id: str,
    game_id: str,
    game_number: int,
    blue_tid: str,
    red_tid: str,
    burned: set[str],
) -> tuple[list[dict], list[dict], set[str]]:
    """Generate a single game's draft respecting Fearless.

    Returns (draft_actions, roster_entries, picked_champions).
    """
    team_names = dict(_TEAMS)

    # Available champions: not burned in this series
    avail_by_role: dict[str, list[str]] = {}
    for role, pool in _POOL_BY_ROLE.items():
        avail_by_role[role] = [c for c in pool if c not in burned]

    # Standard draft order (seq 1-20):
    # Bans:  B B B R R R  (seq 1-6)
    # Picks: B R R B B R  (seq 7-12)
    # Bans:  R R B B      (seq 13-16)
    # Picks: R B B R      (seq 17-20)
    draft_order = [
        # Phase 1 bans
        (1, blue_tid, "ban"), (2, blue_tid, "ban"), (3, blue_tid, "ban"),
        (4, red_tid, "ban"), (5, red_tid, "ban"), (6, red_tid, "ban"),
        # Phase 1 picks
        (7, blue_tid, "pick"), (8, red_tid, "pick"), (9, red_tid, "pick"),
        (10, blue_tid, "pick"), (11, blue_tid, "pick"), (12, red_tid, "pick"),
        # Phase 2 bans
        (13, red_tid, "ban"), (14, red_tid, "ban"),
        (15, blue_tid, "ban"), (16, blue_tid, "ban"),
        # Phase 2 picks
        (17, red_tid, "pick"), (18, blue_tid, "pick"), (19, blue_tid, "pick"),
        (20, red_tid, "pick"),
    ]

    banned_this_game: set[str] = set()
    picked_this_game: set[str] = set()
    blue_picked_roles: set[str] = set()
    red_picked_roles: set[str] = set()

    draft_actions: list[dict] = []
    roster_entries: list[dict] = []

    # Build weighted pools for each team's players
    blue_players = _PLAYERS[blue_tid]
    red_players = _PLAYERS[red_tid]

    for seq, acting_tid, action in draft_order:
        if action == "ban":
            # Pick from meta bans + opponent's likely picks
            ban_pool = [
                c for c in _META_BANS
                if c not in burned and c not in banned_this_game and c not in picked_this_game
            ]
            if not ban_pool:
                # Fallback: pick any available champion
                all_avail = []
                for pool in avail_by_role.values():
                    all_avail.extend(c for c in pool if c not in banned_this_game and c not in picked_this_game)
                ban_pool = all_avail or ["Unknown"]

            # Weight toward top of list (meta priority)
            weights = [max(1, len(ban_pool) - i) for i in range(len(ban_pool))]
            champ = rng.choices(ban_pool, weights=weights, k=1)[0]
            banned_this_game.add(champ)

            draft_actions.append({
                "series_id": series_id,
                "game_id": game_id,
                "seq": seq,
                "action": "ban",
                "team_id": acting_tid,
                "team_name": team_names[acting_tid],
                "champion_id": f"SYN-C-{champ}",
                "champion": champ,
            })
        else:
            # Pick: choose a role that hasn't been filled yet
            players = blue_players if acting_tid == blue_tid else red_players
            filled = blue_picked_roles if acting_tid == blue_tid else red_picked_roles
            unfilled_roles = [r for r in ["top", "jungle", "mid", "bot", "support"] if r not in filled]

            if not unfilled_roles:
                continue  # shouldn't happen with 5 picks per team

            # Pick role weighted by player pool depth
            role = rng.choice(unfilled_roles)

            # Get available champs for this role
            role_avail = [
                c for c in avail_by_role.get(role, [])
                if c not in banned_this_game and c not in picked_this_game
            ]
            if not role_avail:
                # Fallback: any available champion
                for r2 in unfilled_roles:
                    role_avail = [
                        c for c in avail_by_role.get(r2, [])
                        if c not in banned_this_game and c not in picked_this_game
                    ]
                    if role_avail:
                        role = r2
                        break
                if not role_avail:
                    role_avail = ["Unknown"]

            # Find the player for this role
            player = None
            for p in players:
                if p[2] == role:
                    player = p
                    break
            if player is None:
                player = players[0]  # fallback

            # Weight: deep pool players pick more varied, shallow players stick to top
            pool_depth = 8 if player[3] else 4  # deep vs shallow
            weights = []
            for i, _c in enumerate(role_avail):
                w = max(1, pool_depth - i) if i < pool_depth else 1
                weights.append(w)

            champ = rng.choices(role_avail, weights=weights, k=1)[0]
            picked_this_game.add(champ)
            if acting_tid == blue_tid:
                blue_picked_roles.add(role)
            else:
                red_picked_roles.add(role)

            draft_actions.append({
                "series_id": series_id,
                "game_id": game_id,
                "seq": seq,
                "action": "pick",
                "team_id": acting_tid,
                "team_name": team_names[acting_tid],
                "champion_id": f"SYN-C-{champ}",
                "champion": champ,
            })

            # Roster entry
            side = "blue" if acting_tid == blue_tid else "red"
            roster_entries.append({
                "title": "lol",
                "series_id": series_id,
                "game_id": game_id,
                "game_number": str(game_number),
                "team_id": acting_tid,
                "team_name": team_names[acting_tid],
                "side": side,
                "player_id": player[0],
                "player_name": player[1],
                "character_id": f"SYN-C-{champ}",
                "character_name": champ,
                "participation_status": "active",
                "session": "1",
            })

    return draft_actions, roster_entries, picked_this_game
