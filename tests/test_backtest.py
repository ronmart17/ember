"""Unit tests for backtest metric calculations."""

from __future__ import annotations

import numpy as np

from ember_model.backtest import _aggregate_metrics, _bootstrap_ci, _calibration


class TestAggregateMetrics:
    def test_empty(self):
        m = _aggregate_metrics([])
        assert m["n"] == 0

    def test_perfect_predictions(self):
        results = [
            {"top1": 1, "top3": 1, "top5": 1, "log_loss": 0.01, "series_id": "s1"}
            for _ in range(10)
        ]
        m = _aggregate_metrics(results)
        assert m["n"] == 10
        assert m["top1"] == 1.0
        assert m["top3"] == 1.0

    def test_partial_hits(self):
        results = [
            {"top1": 1, "top3": 1, "top5": 1, "log_loss": 0.5, "series_id": "s1"},
            {"top1": 0, "top3": 1, "top5": 1, "log_loss": 1.0, "series_id": "s1"},
            {"top1": 0, "top3": 0, "top5": 1, "log_loss": 2.0, "series_id": "s1"},
            {"top1": 0, "top3": 0, "top5": 0, "log_loss": 3.0, "series_id": "s1"},
        ]
        m = _aggregate_metrics(results)
        assert m["n"] == 4
        assert m["top1"] == 0.25
        assert m["top3"] == 0.5
        assert m["top5"] == 0.75
        assert abs(m["log_loss"] - 1.625) < 0.001


class TestBootstrapCI:
    def test_ci_contains_mean(self):
        rng = np.random.default_rng(42)
        results = [
            {"top1": 1 if i % 3 == 0 else 0, "series_id": f"s{i % 5}"}
            for i in range(50)
        ]
        lo, hi = _bootstrap_ci(results, "top1", rng, n_boot=500)
        mean = sum(r["top1"] for r in results) / len(results)
        assert lo <= mean <= hi

    def test_single_series_returns_point(self):
        rng = np.random.default_rng(42)
        results = [{"top1": 1, "series_id": "s1"}, {"top1": 0, "series_id": "s1"}]
        lo, hi = _bootstrap_ci(results, "top1", rng)
        assert lo == hi  # single series => no variance


class TestCalibration:
    def test_empty(self):
        assert _calibration([]) == []

    def test_counts_every_champion_offered(self):
        rows = [
            {"proba": np.array([0.4, 0.35, 0.25, 0.0]), "champion_index": 0},
            {"proba": np.array([0.4, 0.35, 0.25, 0.0]), "champion_index": 2},
        ]
        by_low = {b["low"]: b for b in _calibration(rows)}
        assert (by_low[0.3]["count"], by_low[0.3]["picks"], by_low[0.3]["observed"]) == (4, 1, 0.25)
        assert abs(by_low[0.3]["mean_predicted"] - 0.375) < 1e-9
        assert (by_low[0.2]["count"], by_low[0.2]["picks"]) == (2, 1)
        assert by_low[0.0]["observed"] == 0
        assert sum(b["picks"] for b in by_low.values()) == len(rows)

    def test_certainty_is_counted(self):
        assert _calibration([{"proba": np.array([1.0, 0.0]), "champion_index": 0}])[-1]["observed"] == 1.0
