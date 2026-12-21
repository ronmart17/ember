"""Entry point: python -m ember_model [--tune] [--backtest] [--patch-weight] [--simulate-timing]"""

from __future__ import annotations

import argparse
import logging
import pickle
import time

import pandas as pd

from ember_data.config import (
    BACKTEST_PICKLE,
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

    # Load tuned params if available
    cache = ensure_cache_dir()
    hl, alpha = 90, 5.0
    tuning_path = cache / TUNING_PICKLE
    if tuning_path.exists():
        with open(tuning_path, "rb") as f:
            tuning = pickle.load(f)
        hl = tuning["best_half_life"]
        alpha = tuning["best_alpha"]
        print(f"Using tuned params: half_life={hl}, alpha={alpha}")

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
    with open(cache / TUNING_PICKLE, "rb") as f:
        tuning = pickle.load(f)
    result = run_patch_weight_experiment(
        rosters, games, drafts, player_roles,
        half_life=tuning["best_half_life"], alpha=tuning["best_alpha"],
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
    from ember_model.propensity import BanModel, EmberPropensityModel, build_champion_index
    from ember_model.series_sim import simulate_series

    games, rosters, drafts, player_roles, pools = _load_cache()

    cache = ensure_cache_dir()
    hl, alpha = 90, 5.0
    tuning_path = cache / TUNING_PICKLE
    if tuning_path.exists():
        with open(tuning_path, "rb") as f:
            tuning = pickle.load(f)
        hl = tuning["best_half_life"]
        alpha = tuning["best_alpha"]

    champion_index = build_champion_index(rosters, games)

    # Load champion mapping
    import json as json_mod
    champ_map_path = cache / "champion_map.json"
    grid_to_ddragon = {}
    if champ_map_path.exists():
        with open(champ_map_path) as f:
            data = json_mod.load(f)
            grid_to_ddragon = data.get("champions", data)

    # Pick two teams from the data
    team_players: dict[str, list[tuple[str, str]]] = {}
    for pid, p in pools.items():
        tid = p.get("team_id", "")
        role = p.get("role", "unknown")
        if tid and role != "unknown":
            if tid not in team_players:
                team_players[tid] = []
            team_players[tid].append((pid, role))

    # Find teams with 5 players
    valid_teams = [tid for tid, pl in team_players.items() if len(pl) >= 5]
    if len(valid_teams) < 2:
        print("Not enough teams with 5 players for simulation")
        return

    t1, t2 = valid_teams[0], valid_teams[1]
    blue_players = team_players[t1][:5]
    red_players = team_players[t2][:5]

    # Fit models
    model = EmberPropensityModel(half_life=hl, alpha=alpha)
    model.fit(rosters, games, player_roles, champion_index=champion_index)

    ban_model = BanModel()
    ban_model.fit(drafts, games, champion_index)

    # Time the simulation
    for n_sims, bo in [(1000, 3), (5000, 3), (1000, 5), (5000, 5)]:
        t0 = time.perf_counter()
        result = simulate_series(
            model, model, blue_players, red_players,
            champion_index, grid_to_ddragon,
            n_sims=n_sims, best_of=bo, seed=42,
            ban_model=ban_model, blue_team_id=t1, red_team_id=t2,
        )
        elapsed = time.perf_counter() - t0
        print(f"  {n_sims:5d} Bo{bo}: {elapsed:.2f}s  (role_fallback_rate={result['role_fallback_rate']:.4f})")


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
    parser.add_argument("--all", action="store_true", help="Run everything")
    args = parser.parse_args()

    if args.all:
        args.tune = args.backtest = args.patch_weight = args.simulate_timing = True

    if not (args.tune or args.backtest or args.patch_weight or args.simulate_timing):
        parser.print_help()
        return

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
