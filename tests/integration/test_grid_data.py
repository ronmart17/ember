"""Integration tests that require real GRID data.

These are automatically skipped when STL_DATA_DIR is not available.
"""

from __future__ import annotations

import json
import os
import pickle
from collections import Counter
from pathlib import Path

import pytest

from ember_data import config
from ember_data.config import ACTIONS_PER_DRAFT
from ember_data.loader import load_games, load_rosters, load_teams


@pytest.fixture(scope="module")
def data_dir():
    return Path(os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter"))


@pytest.fixture(scope="module")
def games(data_dir):
    return load_games(data_dir)


@pytest.fixture(scope="module")
def rosters(data_dir, games):
    return load_rosters(data_dir, valid_game_ids=set(games))


@pytest.fixture(scope="module")
def teams(data_dir):
    return load_teams(data_dir)


class TestGridDataLoading:
    def test_valid_games_count(self, games):
        """Should have ~1700+ valid LoL games."""
        assert len(games) > 1500, f"Expected 1500+ games, got {len(games)}"

    def test_all_games_are_valid(self, games):
        for _gid, g in games.items():
            assert g["session_valid"] == "True"
            assert g["title"] == "lol"

    def test_cloud9_kia_exists(self, teams):
        c9_teams = [t for t in teams if "Cloud9" in t["name"]]
        assert len(c9_teams) > 0, "Cloud9 team not found"

    def test_rosters_have_sides(self, rosters):
        sides = {r["side"] for r in rosters[:100]}
        assert "blue" in sides or "red" in sides


class TestGridDraftExtraction:
    @pytest.fixture(scope="class")
    def drafts(self, data_dir, games):
        from ember_data.drafts import extract_all_drafts

        return extract_all_drafts(data_dir, set(games), max_workers=4)

    def test_draft_count(self, drafts):
        """Should have roughly 1700 * 20 = 34000+ actions."""
        assert len(drafts) > 30000, f"Expected 30000+ draft actions, got {len(drafts)}"

    def test_complete_drafts_ratio(self, drafts):
        """Most drafts should be complete (20 actions)."""
        counts = Counter(d["game_id"] for d in drafts)
        complete = sum(1 for c in counts.values() if c == ACTIONS_PER_DRAFT)
        total = len(counts)
        ratio = complete / total
        assert ratio > 0.95, f"Only {ratio:.1%} complete drafts ({complete}/{total})"

    def test_no_duplicate_actions(self, drafts):
        """No duplicate (game_id, seq, champion) tuples."""
        keys = [(d["game_id"], d["seq"], d["champion"]) for d in drafts]
        assert len(keys) == len(set(keys)), "Duplicate draft actions found"

    def test_cloud9_kia_game_count(self, drafts, teams, rosters):
        """Cloud9 Kia should have ~142 games."""
        c9_ids = {t["team_id"] for t in teams if "Cloud9" in t["name"] and t["title"] == "lol"}
        c9_games = {r["game_id"] for r in rosters if r["team_id"] in c9_ids}
        assert len(c9_games) > 100, f"Cloud9 Kia has {len(c9_games)} games, expected ~142"


def test_published_accuracy_is_what_was_measured():
    """The demo shows the published figures, so they must be the ones the backtest gives."""
    path = config.CACHE_DIR / config.BACKTEST_PICKLE
    if not path.exists():
        pytest.skip("No backtest results on this computer")
    walk_forward = pickle.loads(path.read_bytes())["walk_forward"]
    root = Path(__file__).parents[2]
    published = json.loads((root / "frontend/src/lib/published-results.json").read_text(encoding="utf-8"))
    later = walk_forward["after_tuning"]
    for shown, results, series, since in (
        (published["all"], walk_forward["results"], walk_forward["total_series"], walk_forward["start_date"]),
        (published["later"], later["results"], later["series"], later["since"]),
    ):
        ember = results["ember__in_draft"]["overall"]
        baseline = results["player_most_played__in_draft"]["overall"]
        assert shown == {
            "since": since[:10], "series": series, "n": ember["n"],
            "ember": round(ember["top5"], 3), "baseline": round(baseline["top5"], 3),
        }
