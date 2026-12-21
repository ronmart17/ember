"""API contract tests using synthetic data (no GRID data needed)."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    """Create a test client with synthetic data."""
    os.environ["EMBER_DEMO"] = "1"
    from backend.app import app

    with TestClient(app) as c:
        yield c
    os.environ.pop("EMBER_DEMO", None)


class TestTeamsEndpoint:
    def test_get_teams(self, client):
        resp = client.get("/teams")
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 8
        assert len(data["teams"]) == 8
        # Each team has required fields
        for t in data["teams"]:
            assert "team_id" in t
            assert "name" in t
            assert "series_count" in t

    def test_teams_have_ids(self, client):
        resp = client.get("/teams")
        team_ids = {t["team_id"] for t in resp.json()["teams"]}
        assert len(team_ids) == 8  # all unique


class TestPoolsEndpoint:
    def test_get_pools(self, client):
        resp = client.get("/teams/SYN-T01/pools")
        assert resp.status_code == 200
        data = resp.json()
        assert data["team_id"] == "SYN-T01"
        assert len(data["players"]) == 5

    def test_pool_structure(self, client):
        resp = client.get("/teams/SYN-T01/pools")
        data = resp.json()
        for p in data["players"]:
            assert "player_id" in p
            assert "player_name" in p
            assert "role" in p
            assert "total_games" in p
            assert "champions" in p
            assert p["total_games"] > 0
            for c in p["champions"]:
                assert "champion" in c
                assert "games" in c
                assert "wins" in c
                assert "win_rate" in c
                assert 0 <= c["win_rate"] <= 1

    def test_pool_date_filter(self, client):
        # Synthetic data spans ~2026-01-15 to ~2026-05-15; filter within range
        resp = client.get("/teams/SYN-T01/pools?date_from=2026-01-01T00:00:00Z")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["players"]) > 0

    def test_pool_404(self, client):
        resp = client.get("/teams/NONEXISTENT/pools")
        assert resp.status_code == 404


class TestDraftTendenciesEndpoint:
    def test_get_tendencies(self, client):
        resp = client.get("/teams/SYN-T01/draft-tendencies")
        assert resp.status_code == 200
        data = resp.json()
        assert "bans" in data
        assert "first_rotation_picks" in data
        assert "opponent_bans" in data
        assert "game_count" in data
        assert data["game_count"] > 0

    def test_tendencies_have_side_data(self, client):
        resp = client.get("/teams/SYN-T01/draft-tendencies")
        data = resp.json()
        assert "blue_side_picks" in data
        assert "red_side_picks" in data

    def test_tendencies_404(self, client):
        resp = client.get("/teams/NONEXISTENT/draft-tendencies")
        assert resp.status_code == 404

    def test_tendencies_date_filter(self, client):
        resp = client.get("/teams/SYN-T01/draft-tendencies?date_from=2026-03-01&date_to=2026-09-01")
        assert resp.status_code == 200


class TestFearlessEffectEndpoint:
    def test_get_fearless(self, client):
        resp = client.get("/meta/fearless-effect")
        assert resp.status_code == 200
        data = resp.json()
        assert data["top_n"] == 20
        assert len(data["top_champions"]) > 0
        assert len(data["by_game_number"]) > 0

    def test_fearless_shares_valid(self, client):
        resp = client.get("/meta/fearless-effect")
        data = resp.json()
        for _gn, info in data["by_game_number"].items():
            assert 0 <= info["mean_share"] <= 1
            assert info["sample_size"] > 0


class TestDataInfoEndpoint:
    def test_get_info(self, client):
        resp = client.get("/meta/info")
        assert resp.status_code == 200
        data = resp.json()
        assert data["source"] == "synthetic"
        assert data["total_teams"] == 8
        assert data["total_players"] == 40
        assert data["total_games"] > 0
