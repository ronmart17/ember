"""Scrim ledger: storage, CSV, privacy, and what it changes in the model."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest

from ember_data.scrims import Scrim, ScrimLedger, parse_csv, template_csv, to_csv
from ember_model.propensity import EmberPropensityModel
from ember_model.scrim_weight import comfortable_scrims, scrim_note, scrim_weights, with_scrims
from ember_model.series_sim import BLUE, OPPONENT, RED, Team, simulate_series
from tests.test_api import client  # noqa: F401

PLAYERS = {"p1": "Blaze", "p2": "Él Niño"}
CHAMPIONS = {"Wukong": "Wukong", "MonkeyKing": "Wukong", "Kai'Sa": "Kai'Sa", "Ahri": "Ahri"}
TODAY = "2026-12-22"


def _scrim(champion="Ahri", played_on="2026-12-01", won=True, comfort=3, player="p1"):
    return Scrim(player, PLAYERS[player], champion, played_on, won, comfort)


def _parse(text, existing=()):
    return parse_csv(text, PLAYERS, CHAMPIONS, existing, today=TODAY)


class TestLedger:
    def test_survives_reopening_and_keeps_teams_apart(self, tmp_path):
        path = tmp_path / "scrims.sqlite"
        ids = ScrimLedger(path).add("t1", [_scrim(), _scrim("Wukong", "2026-12-05")])
        ledger = ScrimLedger(path)
        assert [s.champion for s in ledger.entries("t1")] == ["Wukong", "Ahri"]
        assert ledger.entries("t2") == []
        assert ledger.delete("t2", ids) == 0
        assert ledger.delete("t1", ids[:1]) == 1
        assert len(ledger.entries("t1")) == 1

    def test_a_bad_row_saves_nothing(self, tmp_path):
        ledger = ScrimLedger(tmp_path / "scrims.sqlite")
        with pytest.raises(Exception, match="CHECK"):
            ledger.add("t1", [_scrim(), _scrim(comfort=9)])
        assert ledger.entries("t1") == []

    def test_weight_is_remembered(self, tmp_path):
        ledger = ScrimLedger(tmp_path / "scrims.sqlite")
        assert ledger.weight == 0.5
        ledger.weight = 0.25
        assert ScrimLedger(ledger.path).weight == 0.25


class TestCsv:
    def test_export_reads_back_the_same(self):
        scrims = [_scrim(), _scrim("Kai'Sa", won=False, comfort=5, player="p2")]
        rows = _parse("\ufeff" + to_csv(scrims))
        assert [r.scrim for r in rows] == scrims

    def test_reads_excel_dialects_and_spellings(self):
        rows = _parse("Player;Champion;Date;Result;Comfort\nBLAZE;monkey king;12/3/2026;win;\n")
        assert rows[0].scrim == _scrim("Wukong", "2026-12-03")

    def test_reports_every_problem_with_its_line(self):
        rows = _parse("date,player,champion,result,comfort\n2026-12-01,Blaze,Ahri,W,3\n13/45/2026,Nobody,Xyz,draw,9\n")
        assert rows[0].error is None
        assert rows[1].line == 3
        assert all(word in rows[1].error for word in ("date", "Nobody", "Xyz", "W or L", "1 to 5"))
        assert "future" in _parse("date,player,champion,result\n2027-01-01,Blaze,Ahri,W\n")[0].error

    def test_repeats_are_flagged_only_as_often_as_the_ledger_has_them(self):
        text = to_csv([_scrim(), _scrim()])
        assert [r.duplicate for r in _parse(text, [_scrim()])] == [True, False]
        assert [r.duplicate for r in _parse(text)] == [False, False]

    def test_untouched_template_is_empty(self):
        assert _parse(template_csv(PLAYERS.values())) == []

    @pytest.mark.parametrize("text", ["", "hello", "date,player\n1,2"])
    def test_refuses_other_files(self, text):
        with pytest.raises(ValueError, match="columns"):
            _parse(text)


class TestWeight:
    INDEX = ("Ahri", "Kai'Sa", "Wukong")

    def _weights(self, *scrims, weight=0.5, last_game="2026-10-01T00:00:00Z"):
        return scrim_weights(scrims, list(self.INDEX), weight=weight, half_life=30, last_game=last_game)

    def test_comfort_scales_a_scrim(self):
        for comfort, worth in ((1, 0.5 / 3), (3, 0.5), (5, 2.5 / 3)):
            assert self._weights(_scrim(comfort=comfort))["p1"][0] == pytest.approx(worth)

    def test_older_scrims_fade(self):
        w = self._weights(_scrim("Ahri", "2026-12-01"), _scrim("Wukong", "2026-11-01"))["p1"]
        assert w[2] == pytest.approx(w[0] / 2)
        assert self._weights(_scrim(played_on="2026-09-01"))["p1"][0] == pytest.approx(0.25)

    def test_zero_weight_changes_nothing(self):
        assert self._weights(_scrim(), weight=0) == {}

    def test_model_moves_towards_scrims_and_the_original_does_not(self):
        games = {"g": {"started_at": "2026-10-01T00:00:00Z"}}
        rosters = [{"game_id": "g", "player_id": p, "character_name": "Ahri"} for p in ("p1", "p2")]
        model = EmberPropensityModel(half_life=30, alpha=2).fit(
            rosters, games, {"p1": "mid", "p2": "mid"}, champion_index=list(self.INDEX)
        )
        before = model.predict_proba("p1")
        after = with_scrims(model, [_scrim("Wukong")], weight=0.5, last_game="2026-10-01T00:00:00Z")
        assert before[2] == 0 < after.predict_proba("p1")[2]
        assert after.predict_proba("p1").sum() == pytest.approx(1)
        assert (model.predict_proba("p1") == before).all()
        assert (after.predict_proba("p2") == model.predict_proba("p2")).all()

    def test_low_comfort_scrims_do_not_make_a_comfort_pick(self):
        assert comfortable_scrims([_scrim(comfort=2), _scrim(comfort=3)]) == {("p1", "Ahri"): 1}

    def test_note_is_for_picks_nobody_has_seen(self):
        scrims = [_scrim()] * 3
        assert "never shown on stage" in scrim_note("p1", scrims, {}, set())[0]
        assert scrim_note("p1", scrims, {"Ahri": 1}, set()) is None
        assert scrim_note("p1", scrims, {}, {"Ahri"}) is None
        assert scrim_note("p1", scrims[:2], {}, set()) is None


def test_opponent_bans_only_what_it_knows():
    n = 60
    official = np.full((5, n), 1 / n)
    secret = official.copy()
    secret[0] = 0
    secret[0, 7] = 1  # all we want to play, and only we know
    bans = {BLUE: np.full(n, 1 / n), RED: np.full(n, 1 / n)}
    plain = Team(["x"] * 5, official, official > 0, bans)

    def ban_rate(known):
        ours = Team(["o"] * 5, secret, secret > 0, bans, known_proba=known)
        sim = simulate_series(ours, plain, games=[1], our_sides={1: BLUE}, n_sims=2000, seed=1)
        return (sim.bans[0, :, OPPONENT] == 7).any(axis=1).mean()

    assert ban_rate(official) < 0.15 < 0.5 < ban_rate(None)


@pytest.fixture
def ledger(client):  # noqa: F811
    """The demo API with an empty ledger for SYN-T01."""
    url = "/api/teams/SYN-T01/scrims"
    yield client, url
    ids = [e["id"] for e in client.get(url).json()["entries"]]
    if ids:
        client.delete(url, params={"ids": ids})
    client.put(f"{url}/weight", json={"weight": 0.5})


def _unplayed(api):
    """Our top laner and a champion they have never played on stage."""
    player = next(p for p in api.get("/api/teams/SYN-T01/pools").json()["players"] if p["in_lineup"])
    known = {c["champion"] for c in player["champions"]}
    names = [c["name"] for c in api.get("/api/champions").json()["champions"]]
    return player["player_id"], next(n for n in names if n not in known)


class TestApi:
    def _entry(self, pid, champion, **kw):
        return {"player_id": pid, "champion": champion, "played_on": date.today().isoformat(), "won": True} | kw

    def test_scrims_change_our_side_only(self, ledger):
        api, url = ledger
        pid, champion = _unplayed(api)
        predictions = "/api/teams/SYN-T01/predictions"
        official = api.get(predictions).json()
        assert len(api.post(url, json=[self._entry(pid, champion, comfort=5)] * 12).json()["ids"]) == 12

        ours = next(p for p in api.get(predictions, params={"scrims": True}).json()["players"] if p["player_id"] == pid)
        top = ours["predictions"][0]
        assert top["champion"] == champion
        assert top["probability"] > top["official_probability"]
        assert ours["scrims"] == 12
        assert "never shown on stage" in ours["note"]
        assert api.get(predictions).json() == official  # what an opponent scouting us would see

        row = api.get(url).json()["pool"][0]
        assert (row["official_games"], row["scrim_games"], row["comfort_from_scrims"]) == (0, 12, True)

        series = {"our_team_id": "SYN-T01", "opponent_team_id": "SYN-T02", "n_sims": 300}
        plan = api.post("/api/simulate", json=series).json()
        assert plan["scrims_used"] == 12
        assert any(i["scrim"] == "hidden" and i["champion"] == champion for g in plan["games"] for i in g["items"])
        swapped = {"our_team_id": "SYN-T02", "opponent_team_id": "SYN-T01", "n_sims": 300}
        assert api.post("/api/simulate", json=swapped).json()["scrims_used"] == 0

    def test_weight_zero_ignores_them(self, ledger):
        api, url = ledger
        pid, champion = _unplayed(api)
        api.post(url, json=[self._entry(pid, champion)] * 3)
        api.put(f"{url}/weight", json={"weight": 0})
        row = api.get(url).json()["pool"][0]
        assert row["probability"] == row["official_probability"]
        assert not row["comfort_from_scrims"]
        assert api.put(f"{url}/weight", json={"weight": 3}).status_code == 422

    def test_edit_and_delete(self, ledger):
        api, url = ledger
        pid, champion = _unplayed(api)
        [scrim_id] = api.post(url, json=[self._entry(pid, champion)]).json()["ids"]
        assert api.put(f"{url}/{scrim_id}", json=self._entry(pid, champion, won=False, comfort=1)).status_code == 200
        entry = api.get(url).json()["entries"][0]
        assert (entry["won"], entry["comfort"]) == (False, 1)
        assert api.delete(url, params={"ids": [scrim_id]}).status_code == 200
        assert api.delete(url, params={"ids": [scrim_id]}).status_code == 404

    def test_export_then_import_adds_nothing_twice(self, ledger):
        api, url = ledger
        pid, champion = _unplayed(api)
        api.post(url, json=[self._entry(pid, champion)] * 2)
        exported = api.get(f"{url}/export")
        assert "attachment" in exported.headers["content-disposition"]
        body = {"csv": exported.content.decode("utf-8")}
        assert [r["duplicate"] for r in api.post(f"{url}/preview", json=body).json()["rows"]] == [True, True]
        assert api.post(f"{url}/import", json=body).json()["ids"] == []
        assert len(api.post(f"{url}/import", json=body | {"include_duplicates": True}).json()["ids"]) == 2
        assert api.post(f"{url}/import", json={"csv": "nonsense"}).status_code == 422

    def test_refuses_impossible_entries(self, ledger):
        api, url = ledger
        pid, champion = _unplayed(api)
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        bad = [
            self._entry("nobody", champion), self._entry(pid, "Nope"), self._entry(pid, champion, comfort=6),
            self._entry(pid, champion, played_on=tomorrow),
        ]
        assert [api.post(url, json=[e]).status_code for e in bad] == [422] * 4
        assert api.get(url).json()["entries"] == []

    def test_other_websites_are_refused(self, ledger):
        api, url = ledger
        assert api.get(url, headers={"Origin": "https://example.com"}).status_code == 403
        assert api.get(url, headers={"Origin": "http://localhost.example.com"}).status_code == 403
        assert api.get(url, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
        assert api.get(url, headers={"Host": "example.com"}).status_code == 400
        local = api.get(url, headers={"Origin": "http://localhost:5173"})
        assert local.headers["access-control-allow-origin"] == "http://localhost:5173"
