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

    def test_basic_calibration(self):
        results = [
            {"p_actual": 0.9, "top1": 1},
            {"p_actual": 0.8, "top1": 1},
            {"p_actual": 0.1, "top1": 0},
            {"p_actual": 0.05, "top1": 0},
        ]
        cal = _calibration(results, n_bins=10)
        assert len(cal) > 0
        for entry in cal:
            assert 0 <= entry["actual_hit_rate"] <= 1
            assert entry["count"] > 0
