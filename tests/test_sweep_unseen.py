"""Sweep unseen jaanch — synthetic tests, network nahi, farzi paisa."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from paper_trade_bot.sweep_unseen import (  # noqa: E402
    _percentile, evaluate, normalize_candles, random_control, simulate,
    week_bootstrap_lower)

HOUR = 3600_000
START = 1733011200000


def c60(n, price=100.0, start=START):
    return [{"symbol": "BTCUSDT", "open_time_ms": start + i * HOUR,
             "open": price, "high": price, "low": price,
             "close": price, "volume": 1.0} for i in range(n)]


class SimulateTests(unittest.TestCase):
    def test_time_stop_flat_costs_only(self):
        sim = simulate(c60(100), 10, "long", 0.01)
        self.assertEqual(sim["exit_reason"], "time_stop")
        self.assertEqual(sim["holding_minutes"], 2880)
        self.assertAlmostEqual(sim["gross_pnl"], 0.0)
        self.assertLess(sim["pnl"], 0)
        self.assertAlmostEqual(sim["risk_money"], 1.0)

    def test_stop_before_target_same_candle(self):
        rows = c60(100)
        rows[10] = {**rows[10], "high": 110.0, "low": 90.0}
        sim = simulate(rows, 10, "long", 0.01)
        self.assertEqual(sim["exit_reason"], "stop")
        self.assertAlmostEqual(sim["gross_r"], -1.0)

    def test_target_r(self):
        rows = c60(100)
        rows[12] = {**rows[12], "high": 103.0}
        sim = simulate(rows, 10, "long", 0.01)
        self.assertEqual(sim["exit_reason"], "target")
        self.assertAlmostEqual(sim["gross_r"], 2.5)

    def test_data_end_when_hold_truncated(self):
        sim = simulate(c60(30), 10, "long", 0.01)
        self.assertEqual(sim["exit_reason"], "data_end")

    def test_stop_hit_before_data_end_is_closed(self):
        rows = c60(30)
        rows[11] = {**rows[11], "low": 98.0}
        sim = simulate(rows, 10, "long", 0.01)
        self.assertEqual(sim["exit_reason"], "stop")


class BootstrapTests(unittest.TestCase):
    def test_percentile_interpolation(self):
        self.assertAlmostEqual(_percentile([0.0, 10.0], 0.025), 0.25)

    def test_lower_below_mean_and_deterministic(self):
        by_week = {"2025-W01": [1.0, -1.0], "2025-W02": [2.0],
                   "2025-W03": [-0.5, 0.5]}
        a = week_bootstrap_lower(by_week, b=2000, seed=20261230)
        b = week_bootstrap_lower(by_week, b=2000, seed=20261230)
        self.assertEqual(a, b)
        self.assertLess(a, 0.4)

    def test_empty_weeks_none(self):
        self.assertIsNone(week_bootstrap_lower({}, b=10))


class ControlTests(unittest.TestCase):
    def test_normalize_ts_field(self):
        rows = normalize_candles(
            [{"ts": START, "open": 1, "high": 1, "low": 1,
              "close": 1, "volume": 2}], "BTCUSDT")
        self.assertEqual(rows[0]["open_time_ms"], START)

    def test_random_control_deterministic_and_skips_signal(self):
        # 15m flat candles: 60 din, koi signal nahi banega; control
        # ko haath se ek farzi trade de kar jaancho.
        rows15 = [{"ts": START + i * 900_000, "symbol": "BTCUSDT",
                   "open": 100.0, "high": 100.0, "low": 100.0,
                   "close": 100.0, "volume": 1.0}
                  for i in range(60 * 96)]
        trade = {"symbol": "BTCUSDT", "direction": "long",
                 "entry_idx": 500, "stop_pct": 0.01, "gross_r": 0.0,
                 "net_r": -0.14, "opened_at_ms": START + 500 * HOUR}
        end = START + 60 * 24 * HOUR
        a = random_control({"BTCUSDT": rows15}, [trade], START, end,
                           draws=20, seed=20261230)
        b = random_control({"BTCUSDT": rows15}, [trade], START, end,
                           draws=20, seed=20261230)
        self.assertEqual(a["per_trade"], b["per_trade"])
        self.assertEqual(a["skipped_trades"], 0)
        self.assertAlmostEqual(
            a["per_trade"][0]["random_gross_r_mean"], 0.0)

    def test_evaluate_no_data_inconclusive(self):
        r = evaluate({}, draws=5, bootstrap_b=100)
        self.assertEqual(r["trades"], 0)
        self.assertEqual(r["verdict"]["verdict"], "INCONCLUSIVE")
        self.assertEqual(len(r["missing_coins"]), 10)
        self.assertFalse(r["entry_rule_changed"])


if __name__ == "__main__":
    unittest.main()
