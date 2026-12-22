"""Entry point: python -m ember_model [--tune] [--backtest] [--patch-weight] [--simulate-timing]"""

from __future__ import annotations

import argparse
import logging
import pickle
from pathlib import Path

import pandas as pd

from ember_data.config import (
    BACKTEST_PICKLE,
    DEFAULT_DIRICHLET_ALPHA,
    DEFAULT_HALF_LIFE_DAYS,
    DRAFTS_PARQUET,
    GAMES_PARQUET,
    PATCH_WEIGHT_PICKLE,
    POOLS_PICKLE,
    ROSTERS_PARQUET,
    TUNING_PICKLE,
    ensure_cache_dir,
)


def _load_cache():
    cache = ensure_cache_dir()
    games_df = pd.read_parquet(cache / GAMES_PARQUET)
    games = {r["game_id"]: r for r in games_df.to_dict("records")}
    rosters = pd.read_parquet(cache / ROSTERS_PARQUET).to_dict("records")
    drafts = pd.read_parquet(cache / DRAFTS_PARQUET).to_dict("records")
    with open(cache / POOLS_PICKLE, "rb") as f:
        pools = pickle.load(f)
    player_roles = {pid: p.get("role", "unknown") for pid, p in pools.items()}
    return games, rosters, drafts, player_roles, pools


def _settings(cache: Path) -> tuple[float, float]:
    """Half-life and smoothing: tuned on this computer, or else the published ones."""
    path = cache / TUNING_PICKLE
    if not path.exists():
        return DEFAULT_HALF_LIFE_DAYS, DEFAULT_DIRICHLET_ALPHA
    with open(path, "rb") as f:
        tuning = pickle.load(f)
    return tuning["best_half_life"], tuning["best_alpha"]


def cmd_tune(args):
    from ember_model.tuning import tune_hyperparameters

    games, rosters, _drafts, player_roles, _ = _load_cache()
    result = tune_hyperparameters(rosters, games, player_roles)

    cache = ensure_cache_dir()
    with open(cache / TUNING_PICKLE, "wb") as f:
        pickle.dump(result, f)

    print(f"\n=== Tuning Results (elapsed: {result['elapsed_s']}s) ===")
    print(f"Best half_life: {result['best_half_life']} days")
    print(f"Best alpha: {result['best_alpha']}")
    print(f"Best validation log-loss: {result['best_log_loss']}")
    print(f"Train games: {result['train_games']}, Val games: {result['val_games']}")
    print("\nFull grid:")
    for r in sorted(result["grid_results"], key=lambda x: x["log_loss"]):
        print(f"  hl={r['half_life']:3d}  alpha={r['alpha']:5.1f}  log_loss={r['log_loss']:.4f}")


def cmd_backtest(args):
    from ember_model.backtest import run_full_backtest

    games, rosters, drafts, player_roles, _ = _load_cache()

    cache = ensure_cache_dir()
    hl, alpha = _settings(cache)
    print(f"Settings: half_life={hl}, alpha={alpha}")

    result = run_full_backtest(
        rosters, games, drafts, player_roles,
        half_life=hl, alpha=alpha, seed=42,
    )

    with open(cache / BACKTEST_PICKLE, "wb") as f:
        pickle.dump(result, f)

    _print_backtest(result)


def cmd_patch_weight(args):
    from ember_model.patch_weight import DECIDING_MODE, run_patch_weight_experiment

    games, rosters, drafts, player_roles, _ = _load_cache()
    cache = ensure_cache_dir()
    hl, alpha = _settings(cache)
    result = run_patch_weight_experiment(
        rosters, games, drafts, player_roles,
        half_life=hl, alpha=alpha,
    )
    with open(cache / PATCH_WEIGHT_PICKLE, "wb") as f:
        pickle.dump(result, f)

    print(f"\nChange in top-5 ({DECIDING_MODE}), in points. Tuned before {result['split_date'][:10]}, checked after.")
    for t in result["trials"]:
        tune, check = t["tuning"][DECIDING_MODE], t["check"][DECIDING_MODE]
        print(
            f"  x{t['multiplier']:<5} tuning {tune['change'] * 100:+.2f}   check {check['change'] * 100:+.2f} "
            f"[{check['ci'][0] * 100:+.2f}, {check['ci'][1] * 100:+.2f}]"
        )
    print(f"Best x{result['best_multiplier']}: {'helps' if result['kept'] else 'does not help, left out'}"
          f" ({result['elapsed_s']}s)")


def cmd_simulate_timing(args):
    """Time a full request, plan included, on the two teams with the most games."""
    from fastapi.testclient import TestClient

    from backend.app import app

    with TestClient(app, base_url="http://localhost") as client:
        teams = sorted(client.get("/api/teams").json()["teams"], key=lambda t: -t["series_count"])
        for n_sims, bo in [(1000, 3), (5000, 3), (1000, 5), (5000, 5)]:
            result = client.post("/api/simulate", json={
                "our_team_id": teams[0]["team_id"], "opponent_team_id": teams[1]["team_id"],
                "n_sims": n_sims, "best_of": bo,
            }).json()
            print(f"  {n_sims:5d} Bo{bo}: {result['elapsed_s']:.2f}s")


def _print_backtest(result: dict):
    for mode in ["holdout", "walk_forward"]:
        bt = result[mode]
        print(f"\n{'='*70}")
        print(f"  {mode.upper()} BACKTEST")
        print(f"  Params: half_life={bt['params']['half_life']}, alpha={bt['params']['alpha']}")
        if mode == "holdout":
            print(f"  Split: {bt['split_date']} | Train: {bt['train_games']} games | Test: {bt['test_games']} games")
        else:
            print(f"  Walk-forward from {bt['start_date']} | {bt['total_series']} series | {bt['total_refits']} refits")
        print(f"  Elapsed: {bt['elapsed_s']}s")
        print(f"{'='*70}")

        results = bt["results"]
        modes = bt.get("modes", ["naive", "series_aware", "in_draft"])
        model_names = ["ember", "global_popularity", "player_most_played"]

        # Overall table per mode
        for pred_mode in modes:
            print(f"\n  --- Prediction mode: {pred_mode} ---")
            print(f"  {'Model':<22s} {'n':>6s} {'Top-1':>8s} {'Top-3':>8s} {'Top-5':>8s} {'LogLoss':>8s}")
            print(f"  {'-'*22} {'-'*6} {'-'*8} {'-'*8} {'-'*8} {'-'*8}")
            for name in model_names:
                key = f"{name}__{pred_mode}"
                if key not in results:
                    continue
                m = results[key]["overall"]
                ci = results[key]["ci_95"]
                print(
                    f"  {name:<22s} {m['n']:6d} "
                    f"{m['top1']:7.1%} {m['top3']:7.1%} {m['top5']:7.1%} {m['log_loss']:8.3f}"
                )
                print(
                    f"  {'  95% CI':<22s} {'':>6s} "
                    f"[{ci['top1'][0]:.1%},{ci['top1'][1]:.1%}] "
                    f"[{ci['top3'][0]:.1%},{ci['top3'][1]:.1%}] "
                    f"[{ci['top5'][0]:.1%},{ci['top5'][1]:.1%}] "
                    f"[{ci['log_loss'][0]:.3f},{ci['log_loss'][1]:.3f}]"
                )

        # By game number — compare Ember across modes
        print("\n  By game number (Ember Top-5 by mode):")
        hdr = f"  {'G#':>3s} {'n':>5s} {'naive':>8s} {'series':>8s} {'in_drft':>8s}"
        print(hdr)
        print(f"  {'-'*3} {'-'*5} {'-'*8} {'-'*8} {'-'*8}")
        # Collect all game numbers
        all_gns: set[int] = set()
        for pred_mode in modes:
            key = f"ember__{pred_mode}"
            if key in results:
                all_gns.update(results[key].get("by_game_number", {}).keys())
        for gn in sorted(all_gns):
            vals = []
            n_val = 0
            for pred_mode in modes:
                key = f"ember__{pred_mode}"
                gn_data = results.get(key, {}).get("by_game_number", {}).get(gn, {})
                vals.append(gn_data.get("top5", 0))
                n_val = gn_data.get("n", n_val)
            print(f"  {gn:3d} {n_val:5d} " + " ".join(f"{v:7.1%}" for v in vals))


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Ember model: tuning, backtest, simulation timing")
    parser.add_argument("--tune", action="store_true", help="Run hyperparameter tuning")
    parser.add_argument("--backtest", action="store_true", help="Run holdout + walk-forward backtest")
    parser.add_argument("--patch-weight", action="store_true", help="Test extra weight for the current patch")
    parser.add_argument("--simulate-timing", action="store_true", help="Run simulation timing benchmark")
    parser.add_argument("--if-missing", action="store_true", help="Skip what already has a saved result")
    parser.add_argument("--all", action="store_true", help="Run everything")
    args = parser.parse_args()

    if args.all:
        args.tune = args.backtest = args.patch_weight = args.simulate_timing = True

    if not (args.tune or args.backtest or args.patch_weight or args.simulate_timing):
        parser.print_help()
        return

    if args.if_missing:
        cache = ensure_cache_dir()
        args.tune &= not (cache / TUNING_PICKLE).exists()
        args.backtest &= not (cache / BACKTEST_PICKLE).exists()
        args.patch_weight &= not (cache / PATCH_WEIGHT_PICKLE).exists()

    if args.tune:
        print("\n>>> Running hyperparameter tuning...")
        cmd_tune(args)

    if args.backtest:
        print("\n>>> Running backtest...")
        cmd_backtest(args)

    if args.patch_weight:
        print("\n>>> Running patch weight experiment...")
        cmd_patch_weight(args)

    if args.simulate_timing:
        print("\n>>> Running simulation timing benchmark...")
        cmd_simulate_timing(args)


if __name__ == "__main__":
    main()
