"""Player champion pools, team draft tendencies, and Fearless effect analysis."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

# ---------------------------------------------------------------------------
# Player champion pools
# ---------------------------------------------------------------------------

def compute_player_pools(
    rosters: list[dict],
    games: dict[str, dict],
    *,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, dict[str, Any]]:
    """Compute per-player champion pools from roster data.

    Args:
        rosters: Rows from meta/rosters.csv (filtered to LoL, valid games).
        games: {game_id: row} from meta/games.csv.
        date_from: Optional ISO date string lower bound (inclusive).
        date_to: Optional ISO date string upper bound (inclusive).

    Returns:
        {player_id: {
            "player_id": str,
            "player_name": str,
            "team_id": str,
            "team_name": str,
            "total_games": int,
            "unique_champions": int,
            "comfort_count": int,  # champions with >= 3 games
            "champions": [
                {"champion": str, "champion_id": str, "games": int, "wins": int,
                 "win_rate": float, "last_played": str},
                ...
            ]
        }}
    """
    # Filter rosters by date window
    filtered = _filter_by_date(rosters, games, date_from, date_to)

    # Group by player
    player_data: dict[str, dict[str, Any]] = {}
    # Track latest team per player (by game start time)
    player_latest: dict[str, tuple[str, str, str]] = {}  # player_id -> (started_at, team_id, team_name)

    for r in filtered:
        pid = r["player_id"]
        gid = r["game_id"]
        game = games.get(gid)
        if not game:
            continue

        # Track latest appearance for team assignment
        started = game.get("started_at", "")
        prev = player_latest.get(pid)
        if prev is None or started > prev[0]:
            player_latest[pid] = (started, r["team_id"], r["team_name"])

        if pid not in player_data:
            player_data[pid] = {
                "player_id": pid,
                "player_name": r["player_name"],
                "team_id": r["team_id"],
                "team_name": r["team_name"],
                "_champ_stats": defaultdict(lambda: {"games": 0, "wins": 0, "champion_id": "", "last_played": ""}),
            }

        champ = r["character_name"]
        champ_id = r["character_id"]
        stats = player_data[pid]["_champ_stats"][champ]
        stats["games"] += 1
        stats["champion_id"] = champ_id
        stats["last_played"] = max(stats["last_played"], started)
        won = game.get("winner_team_id") == r["team_id"]
        if won:
            stats["wins"] += 1

    # Finalize
    result: dict[str, dict[str, Any]] = {}
    for pid, data in player_data.items():
        # Update team to latest
        if pid in player_latest:
            _, data["team_id"], data["team_name"] = player_latest[pid]

        champ_stats = data.pop("_champ_stats")
        champ_list = []
        for champ, s in sorted(champ_stats.items(), key=lambda x: -x[1]["games"]):
            champ_list.append({
                "champion": champ,
                "champion_id": s["champion_id"],
                "games": s["games"],
                "wins": s["wins"],
                "win_rate": round(s["wins"] / s["games"], 3) if s["games"] else 0.0,
                "last_played": s["last_played"],
            })

        total = sum(c["games"] for c in champ_list)
        comfort = sum(1 for c in champ_list if c["games"] >= 3)

        result[pid] = {
            "player_id": pid,
            "player_name": data["player_name"],
            "team_id": data["team_id"],
            "team_name": data["team_name"],
            "total_games": total,
            "unique_champions": len(champ_list),
            "comfort_count": comfort,
            "champions": champ_list,
        }

    return result


# ---------------------------------------------------------------------------
# Latest series and lineup
# ---------------------------------------------------------------------------

def find_latest_series(rosters: list[dict], games: dict[str, dict], team_id: str) -> dict[str, Any] | None:
    """Describe a team's most recent series and the lineup of its last game.

    Returns None if the team has no games, otherwise:
        {
            "series_id": str,
            "date": str,  # start of the last game
            "opponent_name": str,
            "games": int,
            "lineup": [player_id, ...],  # active players in the last game
            "picks": {player_id: [{"champion": str, "game_number": int}, ...]},
        }
    """
    rows = [r for r in rosters if r["team_id"] == team_id and r["game_id"] in games]
    if not rows:
        return None

    last_game = max((games[r["game_id"]] for r in rows), key=lambda g: g["started_at"])
    series_id = last_game["series_id"]
    lineup: list[str] = []
    picks: dict[str, list[dict[str, Any]]] = defaultdict(list)
    game_ids: set[str] = set()
    for r in rows:
        game = games[r["game_id"]]
        if game["series_id"] != series_id:
            continue
        game_ids.add(game["game_id"])
        if r["character_name"]:
            picks[r["player_id"]].append(
                {"champion": r["character_name"], "game_number": int(game["game_number"])}
            )
        if game is last_game and r.get("participation_status", "active") == "active":
            lineup.append(r["player_id"])

    for player_picks in picks.values():
        player_picks.sort(key=lambda p: p["game_number"])
    opponent = "team2_name" if last_game["team1_id"] == team_id else "team1_name"
    return {
        "series_id": series_id,
        "date": last_game["started_at"],
        "opponent_name": last_game[opponent],
        "games": len(game_ids),
        "lineup": lineup,
        "picks": dict(picks),
    }


# ---------------------------------------------------------------------------
# Head to head
# ---------------------------------------------------------------------------

def compute_head_to_head(
    rosters: list[dict],
    games: dict[str, dict],
    team_a: str,
    team_b: str,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    """Every series between two teams: results newest first, and what was picked in them."""
    met = {
        gid: g for gid, g in games.items()
        if {g["team1_id"], g["team2_id"]} == {team_a, team_b}
        and (not date_from or g["started_at"] >= date_from)
        and (not date_to or g["started_at"] <= date_to)
    }
    by_series: dict[str, list[dict]] = defaultdict(list)
    for g in met.values():
        by_series[g["series_id"]].append(g)

    meetings = [
        {
            "series_id": sid,
            "date": min(g["started_at"] for g in rows),
            "games": len(rows),
            "wins_a": sum(g["winner_team_id"] == team_a for g in rows),
            "wins_b": sum(g["winner_team_id"] == team_b for g in rows),
        }
        for sid, rows in by_series.items()
    ]
    meetings.sort(key=lambda m: m["date"], reverse=True)

    picks: dict[str, Counter] = defaultdict(Counter)
    for r in rosters:
        if r["game_id"] in met and r["character_name"]:
            stats = picks[r["character_name"]]
            stats["a" if r["team_id"] == team_a else "b"] += 1
            stats["wins"] += met[r["game_id"]]["winner_team_id"] == r["team_id"]
    champions = [
        {"champion": c, "picks_a": s["a"], "picks_b": s["b"], "wins": s["wins"]}
        for c, s in sorted(picks.items(), key=lambda kv: (-(kv[1]["a"] + kv[1]["b"]), kv[0]))
    ]
    return {
        "team_a": team_a,
        "team_b": team_b,
        "games": len(met),
        "series_wins_a": sum(m["wins_a"] > m["wins_b"] for m in meetings),
        "series_wins_b": sum(m["wins_b"] > m["wins_a"] for m in meetings),
        "game_wins_a": sum(m["wins_a"] for m in meetings),
        "game_wins_b": sum(m["wins_b"] for m in meetings),
        "meetings": meetings,
        "champions": champions,
    }


# ---------------------------------------------------------------------------
# Team draft tendencies
# ---------------------------------------------------------------------------

def compute_team_tendencies(
    drafts: list[dict],
    games: dict[str, dict],
    team_ids: set[str],
    *,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    """Compute ban, first-rotation pick, and opponent-ban tendencies for a team.

    Returns:
        {
            "team_ids": list[str],
            "game_count": int,
            "bans": [{"champion": str, "count": int}, ...],
            "first_rotation_picks": [{"champion": str, "count": int}, ...],
            "opponent_bans": [{"champion": str, "count": int}, ...],
            "pick_order_by_game_number": {game_number: [{"champion": str, "count": int}, ...]},
        }
    """
    # Filter drafts by date
    team_game_ids = set()
    for d in drafts:
        if d["team_id"] in team_ids:
            team_game_ids.add(d["game_id"])

    filtered_drafts = _filter_drafts_by_date(drafts, games, date_from, date_to)

    own = [d for d in filtered_drafts if d["team_id"] in team_ids]
    own_game_ids = {d["game_id"] for d in own}
    opp = [d for d in filtered_drafts if d["game_id"] in own_game_ids and d["team_id"] not in team_ids]

    bans = Counter(d["champion"] for d in own if d["action"] == "ban")
    # First rotation picks: seq <= 9 (phase 1 picks in the standard draft order)
    first_rot = Counter(d["champion"] for d in own if d["action"] == "pick" and (d.get("seq") or 0) <= 9)
    opp_bans = Counter(d["champion"] for d in opp if d["action"] == "ban")

    # Pick order by game number
    pick_by_gn: dict[int, Counter] = defaultdict(Counter)
    for d in own:
        if d["action"] == "pick":
            gid = d["game_id"]
            game = games.get(gid)
            if game:
                gn = int(game["game_number"])
                pick_by_gn[gn][d["champion"]] += 1

    # Side-specific tendencies
    blue_picks = Counter()
    red_picks = Counter()
    for d in own:
        if d["action"] != "pick":
            continue
        game = games.get(d["game_id"])
        if not game:
            continue
        # Determine side: check if team is team1 or team2 and read their side
        side = _get_team_side(game, d["team_id"])
        if side == "blue":
            blue_picks[d["champion"]] += 1
        elif side == "red":
            red_picks[d["champion"]] += 1

    return {
        "team_ids": sorted(team_ids),
        "game_count": len(own_game_ids),
        "bans": [{"champion": c, "count": n} for c, n in bans.most_common()],
        "first_rotation_picks": [{"champion": c, "count": n} for c, n in first_rot.most_common()],
        "opponent_bans": [{"champion": c, "count": n} for c, n in opp_bans.most_common()],
        "pick_order_by_game_number": {
            gn: [{"champion": c, "count": n} for c, n in picks.most_common()]
            for gn, picks in sorted(pick_by_gn.items())
        },
        "blue_side_picks": [{"champion": c, "count": n} for c, n in blue_picks.most_common()],
        "red_side_picks": [{"champion": c, "count": n} for c, n in red_picks.most_common()],
    }


# ---------------------------------------------------------------------------
# Fearless effect
# ---------------------------------------------------------------------------

def compute_fearless_effect(
    drafts: list[dict],
    games: dict[str, dict],
    *,
    date_from: str | None = None,
    date_to: str | None = None,
    top_n: int = 20,
) -> dict[str, Any]:
    """Compute the Fearless effect: share of top-N meta champions by game number.

    Returns:
        {
            "top_n": int,
            "top_champions": [str, ...],
            "by_game_number": {
                game_number: {"mean_share": float, "sample_size": int}
            }
        }
    """
    filtered_drafts = _filter_drafts_by_date(drafts, games, date_from, date_to)

    # Compute overall presence (picks + bans)
    pick_rate = Counter(d["champion"] for d in filtered_drafts if d["action"] == "pick")
    ban_rate = Counter(d["champion"] for d in filtered_drafts if d["action"] == "ban")
    presence = {c: pick_rate[c] + ban_rate[c] for c in set(pick_rate) | set(ban_rate)}
    top_champs = {c for c, _ in sorted(presence.items(), key=lambda x: -x[1])[:top_n]}

    # Group picks by game
    by_game: dict[str, list[str]] = defaultdict(list)
    for d in filtered_drafts:
        if d["action"] == "pick":
            by_game[d["game_id"]].append(d["champion"])

    # Compute share per game number
    share_by_gn: dict[int, list[float]] = defaultdict(list)
    for gid, picks in by_game.items():
        if len(picks) != 10:  # Only complete drafts
            continue
        game = games.get(gid)
        if not game:
            continue
        gn = int(game["game_number"])
        share = sum(1 for p in picks if p in top_champs) / 10
        share_by_gn[gn].append(share)

    result_by_gn = {}
    for gn in sorted(share_by_gn):
        vals = share_by_gn[gn]
        result_by_gn[gn] = {
            "mean_share": round(sum(vals) / len(vals), 4),
            "sample_size": len(vals),
        }

    return {
        "top_n": top_n,
        "top_champions": sorted(top_champs),
        "by_game_number": result_by_gn,
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_team_side(game: dict, team_id: str) -> str | None:
    """Return 'blue' or 'red' for the given team in a game row."""
    if game.get("team1_id") == team_id:
        return game.get("team1_side")
    if game.get("team2_id") == team_id:
        return game.get("team2_side")
    return None


def _filter_by_date(
    rosters: list[dict],
    games: dict[str, dict],
    date_from: str | None,
    date_to: str | None,
) -> list[dict]:
    """Filter roster rows by game start date."""
    if not date_from and not date_to:
        return rosters
    result = []
    for r in rosters:
        game = games.get(r["game_id"])
        if not game:
            continue
        started = game.get("started_at", "")
        if date_from and started < date_from:
            continue
        if date_to and started > date_to:
            continue
        result.append(r)
    return result


def _filter_drafts_by_date(
    drafts: list[dict],
    games: dict[str, dict],
    date_from: str | None,
    date_to: str | None,
) -> list[dict]:
    """Filter draft rows by game start date."""
    if not date_from and not date_to:
        return drafts
    result = []
    for d in drafts:
        game = games.get(d["game_id"])
        if not game:
            continue
        started = game.get("started_at", "")
        if date_from and started < date_from:
            continue
        if date_to and started > date_to:
            continue
        result.append(d)
    return result
