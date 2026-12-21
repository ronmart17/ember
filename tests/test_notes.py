"""Margin notes must be true counts, and silent when nothing stands out."""

from __future__ import annotations

import numpy as np

from ember_data.pools import compute_head_to_head
from ember_model.notes import build_bans_against, burn_note, pattern_note


def _history(picks: list[tuple[str, str, int]]) -> list[dict]:
    """One series per entry: (champion, side, game number)."""
    return [
        {"started_at": f"{i:04}", "series_id": str(i), "champion": c, "side": side, "game_number": gn,
         "won": (i // 2) % 2 == 0}
        for i, (c, side, gn) in enumerate(picks)
    ]


def test_burn_note_reports_the_model_shift():
    before = np.array([0.4, 0.3, 0.3 - 0.1, 0.1])
    after = np.array([0.0, 0.5, 0.333, 0.167])
    text, detail = burn_note(["A", "B", "C", "D"], before, after, {0})
    assert text == "A gone: B rises from 30% to 50%"
    assert "A 40.0%" in detail


def test_burn_note_ignores_champions_the_player_would_not_pick():
    before = np.array([0.02, 0.98])
    assert burn_note(["A", "B"], before, np.array([0.0, 1.0]), {0}) is None


def test_side_note():
    history = _history([("X", "blue", 1), ("Y", "red", 1)] * 8)
    text, detail = pattern_note(history, ["X"], set(), [])
    assert text == "Never played X on red side"
    assert detail.startswith("All 8 X games were on blue side. 8 of their 16 games")


def test_recent_streak_note():
    history = _history([(f"C{i % 9}", "blue" if i % 2 else "red", 1) for i in range(20)]
                       + [("New", "blue", 1), ("New", "red", 1), ("C1", "blue", 1),
                          ("New", "red", 1), ("C2", "red", 1)])
    assert pattern_note(history, ["New"], set(), []) == (
        "New in 3 of their last 5 series", "Before that, 0 of 20 series.",
    )


def test_dropped_champion_note_skips_burned_ones():
    history = _history([("Old", "blue" if i % 2 else "red", 1) for i in range(20)]
                       + [(f"C{i % 9}", "red", 1) for i in range(20)])
    assert pattern_note(history, [], set(), [])[0] == "No Old in their last 20 games, after 20 before"
    assert pattern_note(history, [], {"Old"}, []) is None


def test_own_pattern_beats_the_meta():
    history = _history([("X", "blue", 1), ("Y", "red", 1)] * 8)
    change = {"champion": "X", "picks": 9, "rate": 0.3, "previous_picks": 1, "previous_rate": 0.02, "teams": 4,
              "chance": 1e-9}
    pulse = {"patch": "16.2", "games": 30, "previous_games": 50, "changes": [change]}
    assert pattern_note(history, ["X"], set(), [], pulse)[0] == "Never played X on red side"


def test_silent_when_nothing_stands_out():
    history = _history([(f"C{i % 5}", "blue" if (i // 5) % 2 else "red", 1 + i % 3) for i in range(20)])
    assert pattern_note(history, ["Never played"], set(), []) is None
    assert pattern_note([], ["X"], set(), []) is None


def test_bans_against_come_from_the_other_team():
    games = {"g": {"started_at": "1"}}
    drafts = [
        {"game_id": "g", "team_id": "a", "action": "ban", "champion": "X"},
        {"game_id": "g", "team_id": "b", "action": "ban", "champion": "Y"},
    ]
    assert build_bans_against(drafts, games) == {"a": [{"Y"}], "b": [{"X"}]}


def test_head_to_head_counts_both_seatings():
    def game(gid: str, series: str, day: str, one: str, two: str, winner: str) -> dict:
        return {"game_id": gid, "series_id": series, "started_at": day, "team1_id": one, "team2_id": two,
                "winner_team_id": winner}

    games = {g["game_id"]: g for g in [
        game("1", "s1", "2026-01-01", "a", "b", "a"),
        game("2", "s1", "2026-01-01", "b", "a", "a"),
        game("3", "s2", "2026-02-01", "b", "a", "b"),
        game("4", "s3", "2026-03-01", "a", "c", "a"),
    ]}
    rosters = [
        {"game_id": "1", "team_id": "a", "character_name": "X"},
        {"game_id": "3", "team_id": "b", "character_name": "X"},
        {"game_id": "4", "team_id": "a", "character_name": "X"},
    ]
    h = compute_head_to_head(rosters, games, "a", "b")
    assert (h["games"], h["series_wins_a"], h["series_wins_b"], h["game_wins_a"], h["game_wins_b"]) == (3, 1, 1, 2, 1)
    assert [m["series_id"] for m in h["meetings"]] == ["s2", "s1"]
    assert h["champions"] == [{"champion": "X", "picks_a": 1, "picks_b": 1, "wins": 2}]
    assert compute_head_to_head(rosters, games, "a", "b", date_from="2026-02-01")["games"] == 1
