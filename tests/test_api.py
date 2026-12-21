"""API contract tests using synthetic data (no GRID data needed)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

# Champions whose key cannot be guessed from the display name
CATALOG = {
    "version": "16.24.1",
    "champions": {"Kai'Sa": "Kaisa", "LeBlanc": "Leblanc", "Renata Glasc": "Renata", "Ahri": "Ahri"},
    "tags": {"Kaisa": ["Marksman"], "Leblanc": ["Assassin", "Mage"], "Renata": ["Support", "Mage"]},
}


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    """Create a test client with synthetic data and an offline Data Dragon catalog."""
    from backend.app import app
    from ember_data import champions

    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("EMBER_DEMO", "1")
        mp.setattr(champions, "load_champion_catalog", lambda *, force=False: CATALOG)
        mp.setenv("EMBER_SCRIM_DB", str(tmp_path_factory.mktemp("scrims") / "scrims.sqlite"))
        with TestClient(app, base_url="http://localhost") as c:
            yield c


class TestTeamsEndpoint:
    def test_get_teams(self, client):
        resp = client.get("/api/teams")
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
        resp = client.get("/api/teams")
        team_ids = {t["team_id"] for t in resp.json()["teams"]}
        assert len(team_ids) == 8  # all unique


class TestPoolsEndpoint:
    def test_get_pools(self, client):
        resp = client.get("/api/teams/SYN-T01/pools")
        assert resp.status_code == 200
        data = resp.json()
        assert data["team_id"] == "SYN-T01"
        assert len(data["players"]) == 5

    def test_pool_structure(self, client):
        resp = client.get("/api/teams/SYN-T01/pools")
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
        resp = client.get("/api/teams/SYN-T01/pools?date_from=2026-01-01T00:00:00Z")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["players"]) > 0

    def test_pool_404(self, client):
        resp = client.get("/api/teams/NONEXISTENT/pools")
        assert resp.status_code == 404


class TestDraftTendenciesEndpoint:
    def test_get_tendencies(self, client):
        resp = client.get("/api/teams/SYN-T01/draft-tendencies")
        assert resp.status_code == 200
        data = resp.json()
        assert "bans" in data
        assert "first_rotation_picks" in data
        assert "opponent_bans" in data
        assert "game_count" in data
        assert data["game_count"] > 0

    def test_tendencies_have_side_data(self, client):
        resp = client.get("/api/teams/SYN-T01/draft-tendencies")
        data = resp.json()
        assert "blue_side_picks" in data
        assert "red_side_picks" in data

    def test_tendencies_404(self, client):
        resp = client.get("/api/teams/NONEXISTENT/draft-tendencies")
        assert resp.status_code == 404

    def test_tendencies_date_filter(self, client):
        resp = client.get("/api/teams/SYN-T01/draft-tendencies?date_from=2026-03-01&date_to=2026-09-01")
        assert resp.status_code == 200


class TestFearlessEffectEndpoint:
    def test_get_fearless(self, client):
        resp = client.get("/api/meta/fearless-effect")
        assert resp.status_code == 200
        data = resp.json()
        assert data["top_n"] == 20
        assert len(data["top_champions"]) > 0
        assert len(data["by_game_number"]) > 0

    def test_fearless_shares_valid(self, client):
        resp = client.get("/api/meta/fearless-effect")
        data = resp.json()
        for _gn, info in data["by_game_number"].items():
            assert 0 <= info["mean_share"] <= 1
            assert info["sample_size"] > 0


class TestDataInfoEndpoint:
    def test_get_info(self, client):
        resp = client.get("/api/meta/info")
        assert resp.status_code == 200
        data = resp.json()
        assert data["source"] == "synthetic"
        assert data["total_teams"] == 8
        assert data["total_players"] == 40
        assert data["total_games"] > 0


class TestChampionsEndpoint:
    def test_keys_come_from_data_dragon(self, client):
        resp = client.get("/api/champions")
        assert resp.status_code == 200
        data = resp.json()
        assert data["version"] == "16.24.1"
        by_name = {c["name"]: c for c in data["champions"]}
        assert by_name["Kai'Sa"]["ddragon_key"] == "Kaisa"
        assert by_name["LeBlanc"]["ddragon_key"] == "Leblanc"
        assert by_name["Renata Glasc"]["ddragon_key"] == "Renata"
        assert by_name["LeBlanc"]["tags"] == ["Assassin", "Mage"]

    def test_unmapped_champions_have_no_key(self, client):
        # The client shows initials for these rather than a guessed URL
        by_name = {c["name"]: c for c in client.get("/api/champions").json()["champions"]}
        assert by_name["Azir"]["ddragon_key"] is None


class TestPredictionsEndpoint:
    URL = "/api/teams/SYN-T01/predictions"

    def test_top5_per_player(self, client):
        data = client.get(self.URL).json()
        assert data["mode"] == "series_aware"
        assert len(data["players"]) == 5
        for player in data["players"]:
            probs = [p["probability"] for p in player["predictions"]]
            assert len(probs) == 5
            assert probs == sorted(probs, reverse=True)
            assert 0 < sum(probs) <= 1
            assert player["effective_games"] <= player["total_games"]

    def test_burned_champions_are_removed_and_renormalised(self, client):
        before = client.get(self.URL).json()["players"][0]
        burned = before["predictions"][0]["champion"]
        after = next(
            p for p in client.get(self.URL, params={"burned": burned}).json()["players"]
            if p["player_id"] == before["player_id"]
        )
        assert burned not in {p["champion"] for p in after["predictions"]}
        runner_up = before["predictions"][1]
        assert after["predictions"][0]["champion"] == runner_up["champion"]
        expected = runner_up["probability"] / (1 - before["predictions"][0]["probability"])
        assert after["predictions"][0]["probability"] == pytest.approx(expected)

    def test_last_series_picks(self, client):
        data = client.get(self.URL).json()
        n_games = data["latest_series"]["games"]
        for player in data["players"]:
            assert len(player["last_series_picks"]) == n_games

    def test_rejects_unknown(self, client):
        assert client.get("/api/teams/NONEXISTENT/predictions").status_code == 404
        assert client.get(self.URL, params={"burned": "Not A Champion"}).status_code == 422


class TestDateWindow:
    def test_empty_window_is_not_an_error(self, client):
        resp = client.get("/api/teams/SYN-T01/pools?date_to=2020-01-01")
        assert resp.status_code == 200
        assert resp.json()["players"] == []

    def test_date_to_includes_the_whole_day(self, client):
        last_day = client.get("/api/meta/info").json()["last_game"][:10]
        full = client.get("/api/teams").json()["teams"]
        for team in full:
            tid = team["team_id"]
            windowed = client.get(f"/api/teams/{tid}/pools?date_to={last_day}").json()
            assert windowed == client.get(f"/api/teams/{tid}/pools").json()


class TestModelQualityEndpoint:
    def test_demo_reports_unavailable(self, client):
        data = client.get("/api/meta/model-quality").json()
        assert data["available"] is False
        assert data["ember_top5"] is None


SERIES = {"our_team_id": "SYN-T01", "opponent_team_id": "SYN-T02", "best_of": 5, "n_sims": 200}


class TestSimulateEndpoint:
    def _post(self, client, **changes):
        return client.post("/api/simulate", json=SERIES | changes)

    def test_prediction_marks_the_five_who_play(self, client):
        players = client.get("/api/teams/SYN-T01/predictions").json()["players"]
        assert sum(p["in_lineup"] for p in players) == 5
        assert all(p["pool_left"] == 1 for p in players)

    def _player(self, client):
        return client.get("/api/teams/SYN-T01/predictions").json()["players"][0]

    def test_plan_for_every_game_left(self, client):
        data = self._post(client, next_game=3).json()
        assert [g["game"] for g in data["games"]] == [3, 4, 5]
        assert [g["our_side"] for g in data["games"]] == ["blue", "red", "blue"]
        assert all(g["items"] for g in data["games"])
        assert len(data["pool_health"]) == 10
        for p in data["pool_health"]:
            left = [g["pool_left"] for g in p["games"]]
            assert left == sorted(left, reverse=True)
            assert all(0 <= x <= 1.0001 for x in left)
        for b in data["burned_before_last"]:
            assert 0 <= b["by_us"] + b["by_them"] <= 1

    def test_lock_changes_the_result(self, client):
        player = self._player(client)
        lock = {"game": 1, "team": "our", "action": "pick", "player_id": player["player_id"],
                "champion": player["predictions"][0]["champion"]}
        assert self._post(client, locks=[lock]).json()["pool_health"] != self._post(client).json()["pool_health"]

    def test_impossible_locks_are_refused(self, client):
        player = self._player(client)
        champ = player["predictions"][0]["champion"]
        lock = {"game": 1, "team": "our", "action": "pick", "player_id": player["player_id"], "champion": champ}
        ban = {"game": 2, "team": "our", "action": "ban", "champion": champ}
        assert self._post(client, locks=[lock], burned=[champ]).status_code == 422
        assert self._post(client, locks=[lock, {**lock, "game": 2}]).status_code == 422
        assert self._post(client, locks=[lock, ban]).status_code == 422
        assert self._post(client, locks=[ban, lock]).status_code == 422
        assert self._post(client, locks=[lock], next_game=2).status_code == 422
        assert self._post(client, locks=[{**lock, "player_id": "nobody"}]).status_code == 422

    def test_patch_changes_are_reported(self, client):
        champ = self._player(client)["predictions"][0]["champion"]
        change = {"champion": champ, "direction": "buff", "strength": "strong"}
        data = self._post(client, patch_changes=[change]).json()
        assert data["adjustments"][0]["champion"] == champ
        assert 1 < data["adjustments"][0]["multiplier"] <= 1.3

    def test_bad_requests(self, client):
        assert self._post(client, opponent_team_id="nope").status_code == 404
        assert self._post(client, opponent_team_id="SYN-T01").status_code == 422
        assert self._post(client, best_of=3, next_game=4).status_code == 422
        assert self._post(client, burned=["Not a champion"]).status_code == 422


def test_all_routes_live_under_api(client):
    assert client.get("/teams").status_code == 404
    paths = client.get("/openapi.json").json()["paths"]
    assert all(p.startswith("/api/") for p in paths)


class TestHeadToHead:
    def test_mirrored(self, client):
        ab = client.get("/api/head-to-head?team_a=SYN-T04&team_b=SYN-T05").json()
        ba = client.get("/api/head-to-head?team_a=SYN-T05&team_b=SYN-T04").json()
        assert len(ab["meetings"]) == 3
        assert ab["games"] == ab["game_wins_a"] + ab["game_wins_b"] == sum(m["games"] for m in ab["meetings"])
        assert (ab["game_wins_a"], ab["series_wins_a"]) == (ba["game_wins_b"], ba["series_wins_b"])
        assert sum(c["picks_a"] for c in ab["champions"]) == ab["games"] * 5

    def test_empty_and_errors(self, client):
        never = client.get("/api/head-to-head?team_a=SYN-T04&team_b=SYN-T05&date_to=2000-01-01")
        assert never.json()["meetings"] == []
        assert client.get("/api/head-to-head?team_a=SYN-T04&team_b=nope").status_code == 404
        assert client.get("/api/head-to-head?team_a=SYN-T04&team_b=SYN-T04").status_code == 422


def test_burning_a_favourite_writes_a_note(client):
    first = client.get("/api/teams/SYN-T01/predictions").json()["players"][0]
    top = first["predictions"][0]["champion"]
    after = client.get("/api/teams/SYN-T01/predictions", params={"burned": top}).json()["players"][0]
    assert after["note"].startswith(f"{top} gone: ")
    assert after["note_detail"]


def test_patch_endpoints(client):
    patch = client.get("/api/meta/info").json()["latest_patch"]
    pulse = client.get("/api/meta/pulse").json()
    assert pulse["patch"] == patch
    assert pulse["games"] > 0
    assert client.get("/api/meta/patch-weight").json() is None  # never measured on demo data
