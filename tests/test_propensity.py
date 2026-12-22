"""Unit tests for propensity models using hand-made fixtures."""

from __future__ import annotations

import numpy as np
import pytest

from ember_model.propensity import (
    EmberPropensityModel,
    GlobalPopularityBaseline,
    PlayerMostPlayedBaseline,
)


@pytest.fixture
def simple_data():
    """Minimal data: 2 players, 3 champions, 4 games."""
    champion_index = ["Ahri", "Jinx", "Thresh"]
    games = {
        "g1": {"game_id": "g1", "started_at": "2026-01-01T00:00:00Z", "winner_team_id": "t1",
               "team1_id": "t1", "team1_side": "blue", "team2_id": "t2", "team2_side": "red"},
        "g2": {"game_id": "g2", "started_at": "2026-02-01T00:00:00Z", "winner_team_id": "t1",
               "team1_id": "t1", "team1_side": "blue", "team2_id": "t2", "team2_side": "red"},
        "g3": {"game_id": "g3", "started_at": "2026-03-01T00:00:00Z", "winner_team_id": "t2",
               "team1_id": "t1", "team1_side": "blue", "team2_id": "t2", "team2_side": "red"},
        "g4": {"game_id": "g4", "started_at": "2026-04-01T00:00:00Z", "winner_team_id": "t1",
               "team1_id": "t1", "team1_side": "blue", "team2_id": "t2", "team2_side": "red"},
    }
    rosters = [
        {"game_id": "g1", "player_id": "p1", "character_name": "Ahri", "team_id": "t1"},
        {"game_id": "g2", "player_id": "p1", "character_name": "Ahri", "team_id": "t1"},
        {"game_id": "g3", "player_id": "p1", "character_name": "Jinx", "team_id": "t1"},
        {"game_id": "g4", "player_id": "p1", "character_name": "Ahri", "team_id": "t1"},
        {"game_id": "g1", "player_id": "p2", "character_name": "Thresh", "team_id": "t2"},
        {"game_id": "g2", "player_id": "p2", "character_name": "Thresh", "team_id": "t2"},
        {"game_id": "g3", "player_id": "p2", "character_name": "Jinx", "team_id": "t2"},
        {"game_id": "g4", "player_id": "p2", "character_name": "Thresh", "team_id": "t2"},
    ]
    player_roles = {"p1": "mid", "p2": "support"}
    return champion_index, games, rosters, player_roles


class TestEmberPropensity:
    def test_probabilities_sum_to_one(self, simple_data):
        champ_idx, games, rosters, roles = simple_data
        model = EmberPropensityModel(half_life=90, alpha=5.0)
        model.fit(rosters, games, roles, champion_index=champ_idx)

        for pid in ["p1", "p2"]:
            proba = model.predict_proba(pid)
            assert abs(proba.sum() - 1.0) < 1e-6, f"Probabilities for {pid} sum to {proba.sum()}"

    def test_most_played_has_highest_prob(self, simple_data):
        champ_idx, games, rosters, roles = simple_data
        model = EmberPropensityModel(half_life=90, alpha=1.0)
        model.fit(rosters, games, roles, champion_index=champ_idx)

        # p1 played Ahri 3 times, Jinx once -> Ahri should be highest
        proba = model.predict_proba("p1")
        ahri_idx = champ_idx.index("Ahri")
        assert proba[ahri_idx] == proba.max()

    def test_recency_boosts_recent(self, simple_data):
        champ_idx, games, rosters, roles = simple_data
        # Very short half-life: recent games dominate
        model_short = EmberPropensityModel(half_life=10, alpha=0.1)
        model_short.fit(rosters, games, roles, champion_index=champ_idx,
                        reference_date="2026-04-01T00:00:00Z")
        # Very long half-life: all games equally weighted
        model_long = EmberPropensityModel(half_life=10000, alpha=0.1)
        model_long.fit(rosters, games, roles, champion_index=champ_idx,
                       reference_date="2026-04-01T00:00:00Z")

        # With short half-life, the most recent game (g4, Ahri) should matter more
        # Both should have Ahri as top, but short HL should give higher Ahri probability
        p_short = model_short.predict_proba("p1")
        p_long = model_long.predict_proba("p1")
        ahri_idx = champ_idx.index("Ahri")
        assert p_short[ahri_idx] >= p_long[ahri_idx] - 0.01  # Allow small tolerance from smoothing

    def test_unknown_player_gets_prior(self, simple_data):
        champ_idx, games, rosters, roles = simple_data
        model = EmberPropensityModel(half_life=90, alpha=5.0)
        model.fit(rosters, games, roles, champion_index=champ_idx)

        proba = model.predict_proba("unknown_player")
        assert abs(proba.sum() - 1.0) < 1e-6
        assert all(p >= 0 for p in proba)

    def test_cutoff_date(self, simple_data):
        champ_idx, games, rosters, roles = simple_data
        # Only use games before March -> p1 played Ahri twice
        model = EmberPropensityModel(half_life=90, alpha=0.1)
        model.fit(rosters, games, roles, champion_index=champ_idx,
                  cutoff_date="2026-03-01T00:00:00Z")

        proba = model.predict_proba("p1")
        # Should only see g1 and g2 (both Ahri) -> Ahri very dominant
        ahri_idx = champ_idx.index("Ahri")
        jinx_idx = champ_idx.index("Jinx")
        assert proba[ahri_idx] > proba[jinx_idx]

    def test_top_k(self, simple_data):
        champ_idx, games, rosters, roles = simple_data
        model = EmberPropensityModel(half_life=90, alpha=1.0)
        model.fit(rosters, games, roles, champion_index=champ_idx)

        top = model.predict_top_k("p1", k=2)
        assert len(top) == 2
        assert top[0][0] == "Ahri"
        assert top[0][1] > top[1][1]


class TestGlobalPopularity:
    def test_probabilities_sum_to_one(self, simple_data):
        champ_idx, games, rosters, _ = simple_data
        model = GlobalPopularityBaseline()
        model.fit(rosters, games, champion_index=champ_idx)

        proba = model.predict_proba("anyone")
        assert abs(proba.sum() - 1.0) < 1e-6

    def test_ignores_player_id(self, simple_data):
        champ_idx, games, rosters, _ = simple_data
        model = GlobalPopularityBaseline()
        model.fit(rosters, games, champion_index=champ_idx)

        p1 = model.predict_proba("p1")
        p2 = model.predict_proba("p2")
        np.testing.assert_array_equal(p1, p2)

    def test_ahri_and_thresh_most_common(self, simple_data):
        champ_idx, games, rosters, _ = simple_data
        model = GlobalPopularityBaseline()
        model.fit(rosters, games, champion_index=champ_idx)

        proba = model.predict_proba("anyone")
        # Ahri: 3 games, Thresh: 3 games, Jinx: 2 games
        ahri_idx = champ_idx.index("Ahri")
        jinx_idx = champ_idx.index("Jinx")
        assert proba[ahri_idx] > proba[jinx_idx]


class TestPlayerMostPlayed:
    def test_probabilities_sum_to_one(self, simple_data):
        champ_idx, games, rosters, _ = simple_data
        model = PlayerMostPlayedBaseline()
        model.fit(rosters, games, champion_index=champ_idx)

        for pid in ["p1", "p2"]:
            proba = model.predict_proba(pid)
            assert abs(proba.sum() - 1.0) < 1e-6

    def test_player_specific(self, simple_data):
        champ_idx, games, rosters, _ = simple_data
        model = PlayerMostPlayedBaseline()
        model.fit(rosters, games, champion_index=champ_idx)

        p1 = model.predict_proba("p1")
        p2 = model.predict_proba("p2")
        # p1 plays mostly Ahri, p2 plays mostly Thresh — different distributions
        assert not np.allclose(p1, p2)


def test_a_fresh_install_uses_the_published_settings():
    """The accuracy figures in the README belong to these. Tuning results are only in a local cache."""
    model = EmberPropensityModel()
    assert (model.half_life, model.alpha) == (30, 20.0)
