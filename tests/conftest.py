"""Shared fixtures for Ember tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest


def pytest_collection_modifyitems(config, items):
    """Auto-skip integration tests when STL_DATA_DIR is not set or doesn't exist."""
    data_dir = Path(os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter"))
    has_data = (data_dir / "lol" / "series.csv").exists()

    skip_marker = pytest.mark.skip(reason="STL_DATA_DIR not available")
    for item in items:
        if "integration" in str(item.fspath) and not has_data:
            item.add_marker(skip_marker)


# ---------------------------------------------------------------------------
# Hand-made fixtures for unit tests
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_games() -> dict[str, dict]:
    """Minimal valid games dict for testing."""
    return {
        "game-001": {
            "title": "lol", "series_id": "series-1", "game_id": "game-001",
            "game_number": "1", "map": "Summoner's Rift", "patch": "14.24",
            "started_at": "2026-06-01T18:00:00Z", "finished": "true",
            "winner_team_id": "team-A",
            "team1_id": "team-A", "team1_name": "Alpha", "team1_side": "blue", "team1_score": "1",
            "team2_id": "team-B", "team2_name": "Beta", "team2_side": "red", "team2_score": "0",
            "session": "1", "session_valid": "True",
        },
        "game-002": {
            "title": "lol", "series_id": "series-1", "game_id": "game-002",
            "game_number": "2", "map": "Summoner's Rift", "patch": "14.24",
            "started_at": "2026-06-01T19:00:00Z", "finished": "true",
            "winner_team_id": "team-B",
            "team1_id": "team-B", "team1_name": "Beta", "team1_side": "blue", "team1_score": "1",
            "team2_id": "team-A", "team2_name": "Alpha", "team2_side": "red", "team2_score": "1",
            "session": "1", "session_valid": "True",
        },
        "game-003": {
            "title": "lol", "series_id": "series-1", "game_id": "game-003",
            "game_number": "3", "map": "Summoner's Rift", "patch": "14.24",
            "started_at": "2026-06-01T20:00:00Z", "finished": "true",
            "winner_team_id": "team-A",
            "team1_id": "team-A", "team1_name": "Alpha", "team1_side": "blue", "team1_score": "2",
            "team2_id": "team-B", "team2_name": "Beta", "team2_side": "red", "team2_score": "1",
            "session": "1", "session_valid": "True",
        },
    }


@pytest.fixture
def sample_rosters() -> list[dict]:
    """Minimal roster data: 5 players per team, 3 games."""
    rosters = []
    team_a_players = [
        ("pA1", "TopA", "Aatrox", "cid-aatrox"),
        ("pA2", "JglA", "Sejuani", "cid-sejuani"),
        ("pA3", "MidA", "Ahri", "cid-ahri"),
        ("pA4", "BotA", "Jinx", "cid-jinx"),
        ("pA5", "SupA", "Thresh", "cid-thresh"),
    ]
    team_b_players = [
        ("pB1", "TopB", "K'Sante", "cid-ksante"),
        ("pB2", "JglB", "Viego", "cid-viego"),
        ("pB3", "MidB", "Syndra", "cid-syndra"),
        ("pB4", "BotB", "Kai'Sa", "cid-kaisa"),
        ("pB5", "SupB", "Nautilus", "cid-nautilus"),
    ]

    # Game 1: standard picks
    champs_g2_a = [("pA1", "TopA", "Gnar", "cid-gnar"), ("pA2", "JglA", "Lee Sin", "cid-leesin"),
                    ("pA3", "MidA", "Orianna", "cid-orianna"), ("pA4", "BotA", "Ezreal", "cid-ezreal"),
                    ("pA5", "SupA", "Leona", "cid-leona")]
    champs_g2_b = [("pB1", "TopB", "Jax", "cid-jax"), ("pB2", "JglB", "Graves", "cid-graves"),
                    ("pB3", "MidB", "Azir", "cid-azir"), ("pB4", "BotB", "Varus", "cid-varus"),
                    ("pB5", "SupB", "Rell", "cid-rell")]
    champs_g3_a = [("pA1", "TopA", "Rumble", "cid-rumble"), ("pA2", "JglA", "Maokai", "cid-maokai"),
                    ("pA3", "MidA", "Corki", "cid-corki"), ("pA4", "BotA", "Xayah", "cid-xayah"),
                    ("pA5", "SupA", "Rakan", "cid-rakan")]
    champs_g3_b = [("pB1", "TopB", "Renekton", "cid-renekton"), ("pB2", "JglB", "Elise", "cid-elise"),
                    ("pB3", "MidB", "Viktor", "cid-viktor"), ("pB4", "BotB", "Jhin", "cid-jhin"),
                    ("pB5", "SupB", "Alistar", "cid-alistar")]

    for game_id, gn, side_a, side_b, a_players, b_players in [
        ("game-001", "1", "blue", "red", team_a_players, team_b_players),
        ("game-002", "2", "red", "blue", champs_g2_a, champs_g2_b),
        ("game-003", "3", "blue", "red", champs_g3_a, champs_g3_b),
    ]:
        for pid, pname, champ, cid in a_players:
            rosters.append({
                "title": "lol", "series_id": "series-1", "game_id": game_id,
                "game_number": gn, "team_id": "team-A", "team_name": "Alpha",
                "side": side_a, "player_id": pid, "player_name": pname,
                "character_id": cid, "character_name": champ,
                "participation_status": "active", "session": "1",
            })
        for pid, pname, champ, cid in b_players:
            rosters.append({
                "title": "lol", "series_id": "series-1", "game_id": game_id,
                "game_number": gn, "team_id": "team-B", "team_name": "Beta",
                "side": side_b, "player_id": pid, "player_name": pname,
                "character_id": cid, "character_name": champ,
                "participation_status": "active", "session": "1",
            })

    return rosters


@pytest.fixture
def sample_drafts() -> list[dict]:
    """Minimal draft data: 3 games, 20 actions each (complete drafts)."""
    drafts = []
    # Game 1: 10 bans + 10 picks
    bans_g1 = [
        ("team-A", "Alpha", "Rumble"), ("team-A", "Alpha", "Viego"),
        ("team-A", "Alpha", "Syndra"), ("team-B", "Beta", "Aatrox"),
        ("team-B", "Beta", "Sejuani"), ("team-B", "Beta", "Ahri"),
    ]
    picks_g1 = [
        ("team-A", "Alpha", "Aatrox"), ("team-B", "Beta", "K'Sante"),
        ("team-B", "Beta", "Viego"), ("team-A", "Alpha", "Sejuani"),
        ("team-A", "Alpha", "Ahri"), ("team-B", "Beta", "Syndra"),
    ]
    bans_g1_p2 = [
        ("team-B", "Beta", "Jinx"), ("team-B", "Beta", "Corki"),
        ("team-A", "Alpha", "Kai'Sa"), ("team-A", "Alpha", "Nautilus"),
    ]
    picks_g1_p2 = [
        ("team-B", "Beta", "Kai'Sa"), ("team-A", "Alpha", "Jinx"),
        ("team-A", "Alpha", "Thresh"), ("team-B", "Beta", "Nautilus"),
    ]

    all_actions_g1 = bans_g1 + picks_g1 + bans_g1_p2 + picks_g1_p2
    action_types = (
        ["ban"] * 6 + ["pick"] * 6 + ["ban"] * 4 + ["pick"] * 4
    )

    for seq, ((tid, tname, champ), atype) in enumerate(zip(all_actions_g1, action_types, strict=True), 1):
        drafts.append({
            "series_id": "series-1", "game_id": "game-001", "seq": seq,
            "action": atype, "team_id": tid, "team_name": tname,
            "champion_id": f"cid-{champ.lower()}", "champion": champ,
        })

    # Games 2 and 3: simplified (just ensure 20 actions each)
    champs_pool = [
        "Gnar", "Lee Sin", "Orianna", "Ezreal", "Leona",
        "Jax", "Graves", "Azir", "Varus", "Rell",
        "Rumble", "Maokai", "Corki", "Xayah", "Rakan",
        "Renekton", "Elise", "Viktor", "Jhin", "Alistar",
    ]
    for game_id, game_champs in [("game-002", champs_pool[:20]), ("game-003", champs_pool[:20])]:
        teams_cycle = [
            "team-A", "team-A", "team-A", "team-B", "team-B", "team-B",
            "team-A", "team-B", "team-B", "team-A", "team-A", "team-B",
            "team-B", "team-B", "team-A", "team-A",
            "team-B", "team-A", "team-A", "team-B",
        ]
        for seq in range(1, 21):
            tid = teams_cycle[seq - 1]
            drafts.append({
                "series_id": "series-1", "game_id": game_id, "seq": seq,
                "action": action_types[seq - 1],
                "team_id": tid,
                "team_name": "Alpha" if tid == "team-A" else "Beta",
                "champion_id": f"cid-{game_champs[seq - 1].lower()}",
                "champion": game_champs[seq - 1],
            })

    return drafts
