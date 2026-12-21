"""Unit tests for draft parsing logic."""

from __future__ import annotations

from ember_data.config import ACTIONS_PER_DRAFT


class TestDraftFixtures:
    """Tests using hand-made draft fixtures."""

    def test_complete_drafts_have_20_actions(self, sample_drafts):
        """Each complete game should have exactly 20 draft actions."""
        from collections import Counter

        counts = Counter(d["game_id"] for d in sample_drafts)
        for game_id, count in counts.items():
            assert count == ACTIONS_PER_DRAFT, (
                f"Game {game_id} has {count} actions, expected {ACTIONS_PER_DRAFT}"
            )

    def test_bans_and_picks_dont_overlap_same_team(self, sample_drafts):
        """Within a single game, no team should both ban and pick the same champion."""
        from collections import defaultdict

        # Group by (game_id, team_id)
        by_game_team: dict[tuple, dict[str, set]] = defaultdict(lambda: {"bans": set(), "picks": set()})
        for d in sample_drafts:
            key = (d["game_id"], d["team_id"])
            by_game_team[key][d["action"] + "s"].add(d["champion"])

        for (game_id, team_id), actions in by_game_team.items():
            overlap = actions["bans"] & actions["picks"]
            assert not overlap, f"Game {game_id}, team {team_id}: same-team ban+pick overlap: {overlap}"

    def test_each_team_picks_5(self, sample_drafts):
        """Each team should pick exactly 5 champions per game."""
        from collections import defaultdict

        picks_per_team: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for d in sample_drafts:
            if d["action"] == "pick":
                picks_per_team[d["game_id"]][d["team_id"]] += 1

        for game_id, teams in picks_per_team.items():
            for team_id, count in teams.items():
                assert count == 5, f"Game {game_id}, team {team_id}: {count} picks, expected 5"

    def test_each_team_bans_5(self, sample_drafts):
        """Each team should ban exactly 5 champions per game."""
        from collections import defaultdict

        bans_per_team: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for d in sample_drafts:
            if d["action"] == "ban":
                bans_per_team[d["game_id"]][d["team_id"]] += 1

        for game_id, teams in bans_per_team.items():
            for team_id, count in teams.items():
                assert count == 5, f"Game {game_id}, team {team_id}: {count} bans, expected 5"

    def test_seq_values_are_1_to_20(self, sample_drafts):
        """Sequence numbers should be 1-20 for each game."""
        from collections import defaultdict

        by_game: dict[str, list[int]] = defaultdict(list)
        for d in sample_drafts:
            by_game[d["game_id"]].append(d["seq"])

        for game_id, seqs in by_game.items():
            assert sorted(seqs) == list(range(1, 21)), (
                f"Game {game_id}: seqs {sorted(seqs)} != [1..20]"
            )

    def test_no_duplicate_picks_in_game(self, sample_drafts):
        """No champion should be picked twice in the same game."""
        from collections import defaultdict

        by_game: dict[str, list[str]] = defaultdict(list)
        for d in sample_drafts:
            if d["action"] == "pick":
                by_game[d["game_id"]].append(d["champion"])

        for game_id, picks in by_game.items():
            assert len(picks) == len(set(picks)), (
                f"Game {game_id}: duplicate picks: {[p for p in picks if picks.count(p) > 1]}"
            )


class TestDraftSyntheticIntegrity:
    """Test draft generation via synthetic data."""

    def test_synthetic_drafts_complete(self):
        """Synthetic drafts should produce complete games."""
        from collections import Counter

        from ember_data.synthetic import generate_synthetic_data

        data = generate_synthetic_data(seed=99)
        counts = Counter(d["game_id"] for d in data["drafts"])
        for game_id, count in counts.items():
            assert count == ACTIONS_PER_DRAFT, (
                f"Synthetic game {game_id} has {count} actions, expected {ACTIONS_PER_DRAFT}"
            )

    def test_synthetic_fearless_no_repeats_in_series(self):
        """Within a synthetic series, no champion should be picked twice (Fearless)."""
        from collections import defaultdict

        from ember_data.synthetic import generate_synthetic_data

        data = generate_synthetic_data(seed=99)
        picks_by_series: dict[str, list[str]] = defaultdict(list)
        for d in data["drafts"]:
            if d["action"] == "pick":
                picks_by_series[d["series_id"]].append(d["champion"])

        for series_id, picks in picks_by_series.items():
            assert len(picks) == len(set(picks)), (
                f"Series {series_id}: Fearless violated, repeated picks: "
                f"{[p for p in picks if picks.count(p) > 1]}"
            )

    def test_synthetic_has_8_teams(self):
        from ember_data.synthetic import generate_synthetic_data

        data = generate_synthetic_data(seed=42)
        assert len(data["teams"]) == 8

    def test_synthetic_has_40_players(self):
        from ember_data.synthetic import generate_synthetic_data

        data = generate_synthetic_data(seed=42)
        assert len(data["players"]) == 40

    def test_synthetic_series_count(self):
        from ember_data.synthetic import generate_synthetic_data

        data = generate_synthetic_data(seed=42)
        series_ids = {g["series_id"] for g in data["games"].values()}
        assert len(series_ids) >= 55, f"Expected ~60 series, got {len(series_ids)}"
