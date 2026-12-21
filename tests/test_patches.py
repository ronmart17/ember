"""Patch order, meta pulse and the patch weight experiment."""

from __future__ import annotations

from ember_data.patches import compute_meta_pulse, latest_patch
from ember_data.synthetic import generate_synthetic_data
from ember_model.backtest import run_walk_forward_backtest
from ember_model.notes import pattern_note
from ember_model.patch_weight import run_patch_weight_experiment


def _season(counts: dict[str, int], picks: dict[str, tuple[str, int]]) -> tuple[list[dict], dict[str, dict]]:
    """counts: games per patch. picks: patch -> (champion, games it was picked in)."""
    games, drafts = {}, []
    for patch, n in counts.items():
        champ, k = picks.get(patch, ("", 0))
        for i in range(n):
            gid = f"{patch}-{i}"
            games[gid] = {"patch": patch, "team1_id": "a", "team2_id": "b"}
            drafts.append({"game_id": gid, "team_id": "a", "action": "pick", "champion": champ if i < k else "Filler"})
            drafts.append({"game_id": gid, "team_id": "b", "action": "ban", "champion": "Banned"})
    return drafts, games


def test_patches_sort_by_number():
    _, games = _season({"16.9": 1, "16.10": 1, "15.24": 1}, {})
    assert latest_patch(games) == "16.10"


def test_pulse_pools_small_patches_and_shows_its_sample():
    drafts, games = _season({"16.1": 50, "16.2": 45, "16.3": 2, "16.4": 30}, {"16.4": ("New", 12)})
    pulse = compute_meta_pulse(drafts, games)
    assert (pulse["patch"], pulse["games"], pulse["previous_games"]) == ("16.4", 30, 47)
    assert pulse["previous_patches"] == ["16.2", "16.3"]
    new = next(c for c in pulse["changes"] if c["champion"] == "New")
    assert (new["picks"], new["previous_picks"], new["teams"]) == (12, 0, 1)
    assert "Banned" not in {c["champion"] for c in pulse["changes"]}


def test_pulse_ignores_small_moves_and_small_samples():
    drafts, games = _season({"16.1": 50, "16.2": 30}, {"16.1": ("X", 10), "16.2": ("X", 9)})
    assert compute_meta_pulse(drafts, games)["changes"] == []
    drafts, games = _season({"16.1": 50, "16.2": 5}, {"16.2": ("X", 5)})
    pulse = compute_meta_pulse(drafts, games)
    assert not pulse["enough_data"] and pulse["changes"] == []


def test_pulse_reaches_the_notes():
    drafts, games = _season({"16.1": 50, "16.2": 30}, {"16.2": ("New", 12)})
    history = [{"started_at": "1", "series_id": "s", "game_number": 1, "side": "red", "champion": "Y", "won": True}]
    note = pattern_note(history, ["New"], set(), [], compute_meta_pulse(drafts, games))
    assert note[0] == "New in 40% of games on patch 16.2, 0% before"
    assert "12 of 30" in note[1] and "0 of 50" in note[1]


def test_experiment_starts_from_the_published_backtest():
    data = generate_synthetic_data()
    roles = {pid: p["role"] for pid, p in data["pools"].items()}
    start = sorted(g["started_at"] for g in data["games"].values())[len(data["games"]) // 3]
    split = sorted(g["started_at"] for g in data["games"].values())[2 * len(data["games"]) // 3]
    args = (data["rosters"], data["games"], data["drafts"], roles)
    published = run_walk_forward_backtest(*args, start_date=start, half_life=30, alpha=20.0)["results"]
    result = run_patch_weight_experiment(
        *args, half_life=30, alpha=20.0, multipliers=(1.0, 3.0), start_date=start, split_date=split,
    )
    same = result["trials"][0]
    for mode in ("series_aware", "in_draft"):
        assert same["check"][mode]["change"] == 0
        n = {part: same[part][mode]["n"] for part in ("tuning", "check")}
        overall = sum(result["baseline"][part][mode] * n[part] for part in n) / sum(n.values())
        assert abs(overall - published[f"ember__{mode}"]["overall"]["top5"]) < 0.005  # ties may rank either way
