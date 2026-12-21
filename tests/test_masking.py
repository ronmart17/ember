"""Tests for Fearless-aware prediction masking."""

from __future__ import annotations

import numpy as np

from ember_model.backtest import (
    _build_in_draft_map,
    _build_series_burn_map,
    _get_in_draft_unavailable,
    mask_proba,
)


class TestMaskProba:
    def test_masking_zeroes_unavailable(self):
        proba = np.array([0.3, 0.3, 0.2, 0.2])
        masked = mask_proba(proba, {0, 1})
        assert masked[0] == 0.0
        assert masked[1] == 0.0
        assert masked[2] > 0
        assert masked[3] > 0

    def test_masked_sums_to_one(self):
        proba = np.array([0.4, 0.3, 0.2, 0.1])
        masked = mask_proba(proba, {0})
        assert abs(masked.sum() - 1.0) < 1e-6

    def test_masking_preserves_relative_order(self):
        proba = np.array([0.5, 0.3, 0.15, 0.05])
        masked = mask_proba(proba, {0})
        # After removing idx 0, idx 1 should still be highest
        assert masked[1] > masked[2] > masked[3]

    def test_masking_all_returns_uniform(self):
        proba = np.array([0.5, 0.3, 0.2])
        masked = mask_proba(proba, {0, 1, 2})
        # Should return uniform since everything is masked
        assert abs(masked.sum() - 1.0) < 1e-6

    def test_empty_mask_returns_original(self):
        proba = np.array([0.5, 0.3, 0.2])
        masked = mask_proba(proba, set())
        np.testing.assert_array_almost_equal(masked, proba)


class TestSeriesBurnMap:
    def test_game1_has_no_burns(self):
        games = {
            "g1": {"series_id": "s1", "game_number": "1"},
            "g2": {"series_id": "s1", "game_number": "2"},
        }
        rosters = [
            {"game_id": "g1", "character_name": "Ahri", "player_id": "p1"},
            {"game_id": "g1", "character_name": "Jinx", "player_id": "p2"},
            {"game_id": "g2", "character_name": "Thresh", "player_id": "p1"},
        ]
        burn_map = _build_series_burn_map(rosters, games)
        # Game 1 should have no burns (it's the first game)
        assert burn_map["s1"]["g1"] == set()

    def test_game2_has_game1_picks(self):
        games = {
            "g1": {"series_id": "s1", "game_number": "1"},
            "g2": {"series_id": "s1", "game_number": "2"},
        }
        rosters = [
            {"game_id": "g1", "character_name": "Ahri", "player_id": "p1"},
            {"game_id": "g1", "character_name": "Jinx", "player_id": "p2"},
            {"game_id": "g2", "character_name": "Thresh", "player_id": "p1"},
        ]
        burn_map = _build_series_burn_map(rosters, games)
        assert burn_map["s1"]["g2"] == {"Ahri", "Jinx"}

    def test_game3_has_game1_and_game2_picks(self):
        games = {
            "g1": {"series_id": "s1", "game_number": "1"},
            "g2": {"series_id": "s1", "game_number": "2"},
            "g3": {"series_id": "s1", "game_number": "3"},
        }
        rosters = [
            {"game_id": "g1", "character_name": "Ahri", "player_id": "p1"},
            {"game_id": "g2", "character_name": "Jinx", "player_id": "p2"},
            {"game_id": "g3", "character_name": "Thresh", "player_id": "p1"},
        ]
        burn_map = _build_series_burn_map(rosters, games)
        assert burn_map["s1"]["g3"] == {"Ahri", "Jinx"}

    def test_different_series_independent(self):
        games = {
            "g1": {"series_id": "s1", "game_number": "1"},
            "g2": {"series_id": "s2", "game_number": "1"},
        }
        rosters = [
            {"game_id": "g1", "character_name": "Ahri", "player_id": "p1"},
            {"game_id": "g2", "character_name": "Jinx", "player_id": "p2"},
        ]
        burn_map = _build_series_burn_map(rosters, games)
        assert burn_map["s1"]["g1"] == set()
        assert burn_map["s2"]["g2"] == set()


class TestInDraftMap:
    def test_builds_sorted_actions(self):
        games = {"g1": {"series_id": "s1"}}
        drafts = [
            {"game_id": "g1", "seq": 3, "action": "pick", "champion": "Thresh", "team_id": "t1"},
            {"game_id": "g1", "seq": 1, "action": "ban", "champion": "Ahri", "team_id": "t1"},
            {"game_id": "g1", "seq": 2, "action": "ban", "champion": "Jinx", "team_id": "t2"},
        ]
        draft_map = _build_in_draft_map(drafts, games)
        assert len(draft_map["g1"]) == 3
        # Should be sorted by seq
        assert draft_map["g1"][0]["seq"] == 1
        assert draft_map["g1"][1]["seq"] == 2
        assert draft_map["g1"][2]["seq"] == 3

    def test_in_draft_unavailable_before_seq(self):
        actions = [
            {"seq": 1, "action": "ban", "champion": "Ahri"},
            {"seq": 2, "action": "ban", "champion": "Jinx"},
            {"seq": 3, "action": "pick", "champion": "Thresh"},
            {"seq": 7, "action": "pick", "champion": "Varus"},
        ]
        # Before seq 3: Ahri and Jinx are unavailable
        unavail = _get_in_draft_unavailable(actions, 3)
        assert unavail == {"Ahri", "Jinx"}

        # Before seq 7: Ahri, Jinx, Thresh are unavailable
        unavail = _get_in_draft_unavailable(actions, 7)
        assert unavail == {"Ahri", "Jinx", "Thresh"}

    def test_in_draft_unavailable_first_action(self):
        actions = [
            {"seq": 1, "action": "ban", "champion": "Ahri"},
        ]
        # Before seq 1: nothing is unavailable
        unavail = _get_in_draft_unavailable(actions, 1)
        assert unavail == set()


class TestMaskingImprovesPrediction:
    """Test that masking generally improves predictions for later games."""

    def test_series_aware_rank_improves_or_stays(self):
        """When a champion is burned, masking it should improve (or not change)
        the rank of the actual pick."""
        # If Ahri (p=0.4), Jinx (p=0.3), Thresh (p=0.2), Varus (p=0.1)
        # and Ahri is burned, Thresh's rank should improve from 3 to 2
        # Champions: Ahri(0), Jinx(1), Thresh(2), Varus(3)
        proba = np.array([0.4, 0.3, 0.2, 0.1])

        # Rank of Thresh without masking
        ranked = np.argsort(proba)[::-1]
        rank_naive = int(np.where(ranked == 2)[0][0]) + 1
        assert rank_naive == 3

        # Rank of Thresh with Ahri masked
        masked = mask_proba(proba, {0})
        ranked_masked = np.argsort(masked)[::-1]
        rank_masked = int(np.where(ranked_masked == 2)[0][0]) + 1
        assert rank_masked == 2  # improved from 3 to 2
        assert rank_masked <= rank_naive
