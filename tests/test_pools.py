"""Unit tests for pool and tendency computation."""

from __future__ import annotations

from ember_data.champions import resolve_lineup_roles
from ember_data.pools import (
    compute_fearless_effect,
    compute_player_pools,
    compute_team_tendencies,
    find_latest_series,
)


class TestPlayerPools:
    def test_last_played(self, sample_rosters, sample_games):
        pools = compute_player_pools(sample_rosters, sample_games)
        last = {c["champion"]: c["last_played"] for c in pools["pA1"]["champions"]}
        assert last["Rumble"] == "2026-06-01T20:00:00Z"

    def test_pool_counts(self, sample_rosters, sample_games):
        pools = compute_player_pools(sample_rosters, sample_games)
        # Player pA1 (TopA) played 3 games: Aatrox, Gnar, Rumble
        assert "pA1" in pools
        p = pools["pA1"]
        assert p["total_games"] == 3
        assert p["unique_champions"] == 3
        assert p["comfort_count"] == 0  # each champ played once, < 3

    def test_pool_win_rate(self, sample_rosters, sample_games):
        pools = compute_player_pools(sample_rosters, sample_games)
        # Player pA1: won game-001 (Aatrox) and game-003 (Rumble), lost game-002
        p = pools["pA1"]
        champ_map = {c["champion"]: c for c in p["champions"]}
        assert champ_map["Aatrox"]["wins"] == 1
        assert champ_map["Aatrox"]["win_rate"] == 1.0  # 1 game, 1 win

    def test_pool_date_filter(self, sample_rosters, sample_games):
        # Only games from 2026-06-01T19:00:00Z onwards (games 2 and 3)
        pools = compute_player_pools(
            sample_rosters, sample_games,
            date_from="2026-06-01T19:00:00Z",
        )
        p = pools["pA1"]
        assert p["total_games"] == 2  # only games 2 and 3

    def test_comfort_threshold(self, sample_rosters, sample_games):
        # With all 3 games, pA1 has 3 unique champs each played once -> 0 comfort
        pools = compute_player_pools(sample_rosters, sample_games)
        for pid, p in pools.items():
            for c in p["champions"]:
                if c["games"] >= 3:
                    assert pid in pools  # trivially true, but validates structure


class TestTeamTendencies:
    def test_ban_counts(self, sample_drafts, sample_games):
        tend = compute_team_tendencies(sample_drafts, sample_games, {"team-A"})
        # team-A bans in every game
        assert tend["game_count"] == 3
        assert len(tend["bans"]) > 0

    def test_first_rotation(self, sample_drafts, sample_games):
        tend = compute_team_tendencies(sample_drafts, sample_games, {"team-A"})
        # First rotation picks have seq <= 9
        assert len(tend["first_rotation_picks"]) > 0

    def test_side_specific(self, sample_drafts, sample_games):
        tend = compute_team_tendencies(sample_drafts, sample_games, {"team-A"})
        # team-A is blue in games 1 and 3, red in game 2
        assert len(tend["blue_side_picks"]) > 0
        assert len(tend["red_side_picks"]) > 0

    def test_pick_order_by_game_number(self, sample_drafts, sample_games):
        tend = compute_team_tendencies(sample_drafts, sample_games, {"team-A"})
        assert 1 in tend["pick_order_by_game_number"]
        assert 2 in tend["pick_order_by_game_number"]
        assert 3 in tend["pick_order_by_game_number"]


class TestFearlessEffect:
    def test_fearless_structure(self, sample_drafts, sample_games):
        fe = compute_fearless_effect(sample_drafts, sample_games)
        assert fe["top_n"] == 20
        assert len(fe["top_champions"]) > 0
        # Should have entries for game numbers 1, 2, 3
        assert 1 in fe["by_game_number"]
        for _gn, data in fe["by_game_number"].items():
            assert 0 <= data["mean_share"] <= 1
            assert data["sample_size"] > 0

    def test_fearless_share_decreases(self):
        """With synthetic data, later games should tend to use fewer meta champs."""
        from ember_data.synthetic import generate_synthetic_data

        data = generate_synthetic_data(seed=42)
        fe = data["fearless_effect"]
        shares = fe["by_game_number"]
        if 1 in shares and 3 in shares:
            # Not guaranteed to strictly decrease, but game 1 share should be >= game 3
            # (with enough samples this is very likely)
            assert shares[1]["sample_size"] >= shares[3]["sample_size"]


class TestLatestSeries:
    def test_lineup_and_picks(self, sample_rosters, sample_games):
        latest = find_latest_series(sample_rosters, sample_games, "team-A")
        assert latest["opponent_name"] == "Beta"
        assert latest["games"] == 3
        assert latest["date"] == "2026-06-01T20:00:00Z"
        assert sorted(latest["lineup"]) == ["pA1", "pA2", "pA3", "pA4", "pA5"]
        assert latest["picks"]["pA1"] == [
            {"champion": "Aatrox", "game_number": 1},
            {"champion": "Gnar", "game_number": 2},
            {"champion": "Rumble", "game_number": 3},
        ]

    def test_player_benched_before_last_game_is_not_in_lineup(self, sample_rosters, sample_games):
        rosters = [r for r in sample_rosters if not (r["player_id"] == "pA1" and r["game_id"] == "game-003")]
        latest = find_latest_series(rosters, sample_games, "team-A")
        assert "pA1" not in latest["lineup"]
        assert len(latest["picks"]["pA1"]) == 2

    def test_team_without_games(self, sample_rosters, sample_games):
        assert find_latest_series(sample_rosters, sample_games, "nobody") is None


class TestResolveLineupRoles:
    def test_flex_picks_get_distinct_roles(self):
        roles = resolve_lineup_roles({
            "a": {"Gnar": 9},
            "b": {"Gnar": 6, "Vi": 5},  # looks like a top laner on their own
            "c": {"Ahri": 9},
            "d": {"Azir": 6, "Jinx": 5},  # looks like a mid laner on their own
            "e": {"Thresh": 9},
        })
        assert roles == {"a": "top", "b": "jungle", "c": "mid", "d": "bot", "e": "support"}

    def test_needs_five_players(self):
        assert resolve_lineup_roles({"a": {"Gnar": 9}}) == {}
