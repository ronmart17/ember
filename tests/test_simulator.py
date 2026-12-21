"""Series simulator: Fearless and draft rules hold in every simulated series."""

from __future__ import annotations

import itertools

import numpy as np
import pytest

from ember_model.patch_changes import adjust, games_seen_on_patch, multiplier
from ember_model.recommendations import playable_if_we_wait, recommend
from ember_model.series_sim import BLUE, DRAFT_ORDER, OPPONENT, OUR, RED, Intent, Lock, Team, simulate_series

N_CHAMPS = 90
GAMES = [1, 2, 3, 4, 5]
SIDES = {g: BLUE if g % 2 else RED for g in GAMES}


def _team(seed: int) -> Team:
    rng = np.random.default_rng(seed)
    proba = rng.dirichlet(np.full(N_CHAMPS, 0.2), size=5)
    return Team(
        players=[f"{seed}-{i}" for i in range(5)],
        pick_proba=proba,
        comfort=proba > 0.02,
        ban_proba={BLUE: rng.dirichlet(np.ones(N_CHAMPS)), RED: rng.dirichlet(np.ones(N_CHAMPS))},
    )


@pytest.fixture(scope="module")
def teams():
    return _team(1), _team(2)


def _run(teams, **kw):
    kw = {"games": GAMES, "our_sides": SIDES, "n_sims": 300, "seed": 7} | kw
    return simulate_series(*teams, **kw)


def _recommend(teams, sim, locks=(), burned=()):
    champions = [f"C{i}" for i in range(N_CHAMPS)]
    return recommend(
        sim, *teams, champions, (teams[0].players, teams[1].players),
        our_sides=SIDES, burned=set(burned), locks=list(locks), seed=7,
    )


def test_draft_order_is_official():
    assert [a for _, a in DRAFT_ORDER].count("ban") == [a for _, a in DRAFT_ORDER].count("pick") == 10
    for side in (BLUE, RED):
        assert [s for s, a in DRAFT_ORDER if a == "ban"].count(side) == 5
        assert [s for s, a in DRAFT_ORDER if a == "pick"].count(side) == 5


def test_no_champion_is_picked_twice_in_a_series(teams):
    burned = [3, 4]
    picks = _run(teams, burned=burned).picks.transpose(1, 0, 2, 3).reshape(300, -1)
    assert all(len(set(row)) == 50 for row in picks)
    assert not np.isin(picks, burned).any()


def test_bans_and_picks_never_collide(teams):
    sim = _run(teams)
    for g in range(5):
        drafted = np.concatenate([sim.picks[g].reshape(300, 10), sim.bans[g].reshape(300, 10)], axis=1)
        assert all(len(set(row)) == 20 for row in drafted)
        assert np.take_along_axis(sim.open_before[g], drafted, axis=1).all()


def test_pools_only_shrink(teams):
    sim = _run(teams)
    left = [sim.pool_left(teams[0], g) for g in GAMES]
    assert np.allclose(left[0], 1)
    assert all((a >= b - 1e-6).all() for a, b in itertools.pairwise(left))
    assert (left[-1] >= -1e-6).all()


def test_same_seed_same_series(teams):
    assert (_run(teams).picks == _run(teams).picks).all()
    assert (_run(teams).picks != _run(teams, seed=8).picks).any()


def test_locks_always_happen(teams):
    pick = Lock(game=3, team=OPPONENT, action="pick", champion=5, player=2)
    ban = Lock(game=1, team=OUR, action="ban", champion=9)
    sim = _run(teams, locks=[pick, ban])
    assert (sim.picks[2, :, OPPONENT, 2] == 5).all()
    assert not (sim.picks[:2] == 5).any()  # kept for game 3
    assert (sim.bans[0, :, OUR] == 9).any(axis=1).all()
    assert not (sim.picks[0] == 9).any()
    assert all(len(set(row)) == 50 for row in sim.picks.transpose(1, 0, 2, 3).reshape(300, -1))


def test_five_locked_picks(teams):
    locks = [Lock(1, OUR, "pick", 10 + p, p) for p in range(5)]
    assert (_run(teams, locks=locks).picks[0, :, OUR] == np.arange(10, 15)).all()


def test_an_intent_is_held_but_can_be_lost(teams):
    champ = int(teams[1].pick_proba.sum(axis=0).argmax())
    sim = _run(teams, intents=[Intent(game=4, player=0, champion=champ)])
    assert not (sim.picks[:3, :, OUR] == champ).any()
    assert not (sim.bans[3, :, OUR] == champ).any()
    got = (sim.picks[3, :, OUR, 0] == champ).mean()
    assert 0 < got < 1
    assert (sim.picks[:, :, OPPONENT] == champ).any()


def test_plan_uses_each_champion_and_player_once_per_game(teams):
    sim = _run(teams)
    items, effect = _recommend(teams, sim)
    ours = [i for i in items if i.type != "ban"]
    assert {i.type for i in items} == {"burn", "save", "ban"}
    assert len({i.champion for i in ours}) == len(ours)
    assert len({(i.game, i.player) for i in ours}) == len(ours)
    assert all(teams[0].comfort[i.player, i.champion] for i in ours)
    assert all(i.game < 5 for i in ours if i.type == "burn")
    for g in GAMES:
        assert not {i.champion for i in ours if i.game == g} & {
            i.champion for i in items if i.type == "ban" and i.game == g
        }
    assert list(effect.by_game) == GAMES
    assert all(0 <= share <= 1 for pair in effect.by_game.values() for share in pair)
    assert effect.with_plan == pytest.approx(np.mean([w for w, _ in effect.by_game.values()]))


def test_plan_respects_burned_and_locked(teams):
    base = next(i for i in _recommend(teams, _run(teams))[0] if i.type != "ban")
    burned = _recommend(teams, _run(teams, burned=[base.champion]), burned=[base.champion])[0]
    assert base.champion not in {i.champion for i in burned}
    lock = Lock(base.game, OUR, "pick", base.champion, base.player)
    locked = _recommend(teams, _run(teams, locks=[lock]), locks=[lock])[0]
    assert (base.game, base.player) not in {(i.game, i.player) for i in locked if i.type != "ban"}


def test_last_game_alone(teams):
    items, _ = _recommend(teams, _run(teams, games=[5]))
    assert {i.type for i in items} == {"save", "ban"}


def test_waiting_never_helps_availability(teams):
    sim = _run(teams)
    champ = int(teams[1].pick_proba.sum(axis=0).argmax())
    assert playable_if_we_wait(sim, champ, 5)[0] <= playable_if_we_wait(sim, champ, 1)[0]


def test_patch_changes_fade_and_stay_probabilities():
    assert multiplier("buff", "strong", 0) == pytest.approx(1.30)
    assert multiplier("buff", "strong", 10) == pytest.approx(1.15)
    assert multiplier("nerf", "light", 0) == pytest.approx(1 / 1.15)
    assert 1 < multiplier("buff", "light", 500) < 1.01
    adjusted = adjust(np.array([[0.5, 0.5], [0.0, 1.0]]), {0: 1.3})
    assert np.allclose(adjusted.sum(axis=1), 1)
    assert adjusted[0, 0] == pytest.approx(0.65 / 1.15)
    assert adjusted[1, 0] == 0


def test_games_seen_counts_picks_and_bans_once_per_game():
    games = {"a": {"patch": "2"}, "b": {"patch": "2"}, "old": {"patch": "1"}}
    drafts = [
        {"game_id": "a", "action": "ban", "champion": "X"},
        {"game_id": "a", "action": "pick", "champion": "X"},
        {"game_id": "b", "action": "ban", "champion": "X"},
        {"game_id": "old", "action": "pick", "champion": "X"},
    ]
    assert games_seen_on_patch(drafts, games, "2") == {"X": 2}
