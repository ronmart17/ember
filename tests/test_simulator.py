"""Unit tests for draft and series simulators."""

from __future__ import annotations

import numpy as np
import pytest

from ember_model.draft_sim import DRAFT_ORDER, simulate_draft
from ember_model.propensity import EmberPropensityModel


@pytest.fixture
def sim_setup():
    """Set up models and players for simulation tests."""
    champion_index = [
        "Aatrox", "Ahri", "Alistar", "Azir", "Corki",
        "Ezreal", "Gnar", "Jax", "Jinx", "Karma",
        "Lee Sin", "Leona", "Lulu", "Maokai",
        "Nautilus", "Orianna", "Rell", "Sejuani",
        "Thresh", "Varus",
    ]
    games = {
        f"g{i}": {
            "game_id": f"g{i}",
            "started_at": f"2026-0{i}-01T00:00:00Z",
            "winner_team_id": "t1",
            "team1_id": "t1", "team1_side": "blue",
            "team2_id": "t2", "team2_side": "red",
        }
        for i in range(1, 6)
    }
    # Give each player a few games on different champs
    rosters = [
        {"game_id": "g1", "player_id": "bTop", "character_name": "Aatrox", "team_id": "t1"},
        {"game_id": "g1", "player_id": "bJgl", "character_name": "Sejuani", "team_id": "t1"},
        {"game_id": "g1", "player_id": "bMid", "character_name": "Ahri", "team_id": "t1"},
        {"game_id": "g1", "player_id": "bBot", "character_name": "Jinx", "team_id": "t1"},
        {"game_id": "g1", "player_id": "bSup", "character_name": "Thresh", "team_id": "t1"},
        {"game_id": "g1", "player_id": "rTop", "character_name": "Aatrox", "team_id": "t2"},
        {"game_id": "g1", "player_id": "rJgl", "character_name": "Lee Sin", "team_id": "t2"},
        {"game_id": "g1", "player_id": "rMid", "character_name": "Orianna", "team_id": "t2"},
        {"game_id": "g1", "player_id": "rBot", "character_name": "Varus", "team_id": "t2"},
        {"game_id": "g1", "player_id": "rSup", "character_name": "Nautilus", "team_id": "t2"},
        # Add more games for variety
        {"game_id": "g2", "player_id": "bTop", "character_name": "Aatrox", "team_id": "t1"},
        {"game_id": "g2", "player_id": "bMid", "character_name": "Orianna", "team_id": "t1"},
        {"game_id": "g2", "player_id": "bBot", "character_name": "Varus", "team_id": "t1"},
        {"game_id": "g2", "player_id": "rTop", "character_name": "Aatrox", "team_id": "t2"},
        {"game_id": "g2", "player_id": "rMid", "character_name": "Ahri", "team_id": "t2"},
    ]
    player_roles = {
        "bTop": "top", "bJgl": "jungle", "bMid": "mid", "bBot": "bot", "bSup": "support",
        "rTop": "top", "rJgl": "jungle", "rMid": "mid", "rBot": "bot", "rSup": "support",
    }
    blue_players = [("bTop", "top"), ("bJgl", "jungle"), ("bMid", "mid"), ("bBot", "bot"), ("bSup", "support")]
    red_players = [("rTop", "top"), ("rJgl", "jungle"), ("rMid", "mid"), ("rBot", "bot"), ("rSup", "support")]

    model = EmberPropensityModel(half_life=90, alpha=5.0)
    model.fit(rosters, games, player_roles, champion_index=champion_index)

    grid_to_ddragon = {
        "Aatrox": "Aatrox", "Ahri": "Ahri", "Alistar": "Alistar",
        "Azir": "Azir", "Corki": "Corki", "Ezreal": "Ezreal",
        "Gnar": "Gnar", "Jax": "Jax", "Jinx": "Jinx", "Karma": "Karma",
        "Lee Sin": "LeeSin", "Leona": "Leona", "Lulu": "Lulu",
        "Maokai": "Maokai", "Nautilus": "Nautilus", "Orianna": "Orianna",
        "Rell": "Rell", "Sejuani": "Sejuani", "Thresh": "Thresh",
        "Varus": "Varus",
    }

    return model, blue_players, red_players, champion_index, grid_to_ddragon


class TestDraftOrder:
    def test_draft_has_20_actions(self):
        assert len(DRAFT_ORDER) == 20

    def test_10_bans_10_picks(self):
        bans = sum(1 for _, a in DRAFT_ORDER if a == "ban")
        picks = sum(1 for _, a in DRAFT_ORDER if a == "pick")
        assert bans == 10
        assert picks == 10

    def test_each_side_bans_5(self):
        blue_bans = sum(1 for s, a in DRAFT_ORDER if s == 0 and a == "ban")
        red_bans = sum(1 for s, a in DRAFT_ORDER if s == 1 and a == "ban")
        assert blue_bans == 5
        assert red_bans == 5

    def test_each_side_picks_5(self):
        blue_picks = sum(1 for s, a in DRAFT_ORDER if s == 0 and a == "pick")
        red_picks = sum(1 for s, a in DRAFT_ORDER if s == 1 and a == "pick")
        assert blue_picks == 5
        assert red_picks == 5


class TestDraftSimulator:
    def test_produces_20_actions(self, sim_setup):
        model, blue_p, red_p, champ_idx, g2d = sim_setup
        rng = np.random.default_rng(42)
        result = simulate_draft(model, model, blue_p, red_p, champ_idx, g2d, rng)
        assert len(result["actions"]) == 20

    def test_no_duplicate_picks(self, sim_setup):
        model, blue_p, red_p, champ_idx, g2d = sim_setup
        rng = np.random.default_rng(42)
        result = simulate_draft(model, model, blue_p, red_p, champ_idx, g2d, rng)
        picks = [a[3] for a in result["actions"] if a[2] == "pick"]
        assert len(picks) == len(set(picks)), f"Duplicate picks: {picks}"

    def test_5_roles_per_team(self, sim_setup):
        model, blue_p, red_p, champ_idx, g2d = sim_setup
        rng = np.random.default_rng(42)
        result = simulate_draft(model, model, blue_p, red_p, champ_idx, g2d, rng)
        assert len(result["blue_picks"]) == 5
        assert len(result["red_picks"]) == 5

    def test_fearless_excludes_burned(self, sim_setup):
        model, blue_p, red_p, champ_idx, g2d = sim_setup
        rng = np.random.default_rng(42)
        burned = {"Aatrox", "Ahri"}
        result = simulate_draft(model, model, blue_p, red_p, champ_idx, g2d, rng, burned=burned)
        all_champs = [a[3] for a in result["actions"]]
        for c in burned:
            assert c not in all_champs, f"Burned champion {c} appeared in draft"

    def test_deterministic_with_seed(self, sim_setup):
        model, blue_p, red_p, champ_idx, g2d = sim_setup
        r1 = simulate_draft(model, model, blue_p, red_p, champ_idx, g2d, np.random.default_rng(99))
        r2 = simulate_draft(model, model, blue_p, red_p, champ_idx, g2d, np.random.default_rng(99))
        assert r1["actions"] == r2["actions"]


class TestSeriesSimulator:
    def test_simulation_runs(self, sim_setup):
        from ember_model.series_sim import simulate_series

        model, blue_p, red_p, champ_idx, g2d = sim_setup
        result = simulate_series(
            model, model, blue_p, red_p, champ_idx, g2d,
            n_sims=10, best_of=3, seed=42,
        )
        assert result["n_sims"] == 10
        assert result["best_of"] == 3
        assert result["elapsed_s"] > 0
        assert len(result["burn_probs"]) > 0
        assert len(result["recommendations"]) >= 0

    def test_deterministic(self, sim_setup):
        from ember_model.series_sim import simulate_series

        model, blue_p, red_p, champ_idx, g2d = sim_setup
        r1 = simulate_series(model, model, blue_p, red_p, champ_idx, g2d, n_sims=5, best_of=3, seed=42)
        r2 = simulate_series(model, model, blue_p, red_p, champ_idx, g2d, n_sims=5, best_of=3, seed=42)
        assert r1["burn_probs"] == r2["burn_probs"]

    def test_reports_role_fallbacks(self, sim_setup):
        from ember_model.series_sim import simulate_series

        model, blue_p, red_p, champ_idx, g2d = sim_setup
        result = simulate_series(
            model, model, blue_p, red_p, champ_idx, g2d,
            n_sims=10, best_of=5, seed=42,
        )
        assert "role_fallbacks" in result
        assert "role_fallback_rate" in result
