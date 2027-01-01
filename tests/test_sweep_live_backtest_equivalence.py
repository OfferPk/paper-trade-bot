"""Sweep live-vs-backtest barabari — synthetic tests, network nahi."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from paper_trade_bot.sweep_live_backtest_equivalence import (  # noqa: E402
    classify_backtest_signals, compare_coin, compare_signal_dicts,
    live_signal_at, net_by_month_coin_top5)

HOUR = 3600_000
START = 1733011200000


def c60(n, price=100.0):
    return [{"symbol": "BTCUSDT", "open_time_ms": START + i * HOUR,
             "open": price, "high": price, "low": price,
             "close": price, "volume": 1.0} for i in range(n)]


def sig(stop_dist=1.5):
    return {"direction": "long", "stop_dist": stop_dist, "rr": 2.5,
            "hold_hours": 48}


class LiveGateTests(unittest.TestCase):
    def test_live_gate_below_212_candles(self):
        self.assertIsNone(live_signal_at(c60(211), 210))

    def test_flat_candles_no_signal_either_path(self):
        r = compare_coin("BTCUSDT", c60(400))
        self.assertEqual(r["live_signals"], 0)
        self.assertEqual(r["backtest_signals_all_candles"], 0)
        self.assertEqual(r["unexplained"], 0)


class CompareDictsTests(unittest.TestCase):
    def test_exact_equal_no_mismatch(self):
        rows = c60(300)
        r = compare_signal_dicts("BTCUSDT", rows, {250: sig()},
                                 {250: sig()})
        self.assertEqual(r["mismatch_rows"], [])
        self.assertEqual(
            r["stop_target_common_entry"]["exact"], 1)

    def test_tiny_stop_dist_diff_explained_but_recorded(self):
        rows = c60(300)
        r = compare_signal_dicts(
            "BTCUSDT", rows, {250: sig(1.5 * (1 + 1e-11))},
            {250: sig()})
        self.assertEqual(r["counts"]["stop_dist"], 1)
        self.assertEqual(r["counts"]["stop_dist_unexplained"], 0)
        self.assertEqual(r["unexplained_rows"], [])
        self.assertEqual(r["mismatch_rows"][0]["kind"], "stop_dist")
        self.assertIn("live_stop", r["mismatch_rows"][0])
        self.assertIn("backtest_stop", r["mismatch_rows"][0])

    def test_large_stop_dist_diff_unexplained(self):
        rows = c60(300)
        r = compare_signal_dicts("BTCUSDT", rows,
                                 {250: sig(1.6)}, {250: sig()})
        self.assertEqual(r["counts"]["stop_dist_unexplained"], 1)
        self.assertEqual(len(r["unexplained_rows"]), 1)

    def test_only_live_mid_series_unexplained(self):
        rows = c60(300)
        r = compare_signal_dicts("BTCUSDT", rows, {250: sig()}, {})
        self.assertEqual(r["counts"]["only_live"], 1)
        self.assertEqual(len(r["unexplained_rows"]), 1)

    def test_only_live_last_candle_boundary_explained(self):
        rows = c60(300)
        r = compare_signal_dicts("BTCUSDT", rows, {299: sig()}, {})
        self.assertEqual(r["counts"]["boundary_only_live"], 1)
        self.assertEqual(r["unexplained_rows"], [])

    def test_only_backtest_at_210_boundary_explained(self):
        rows = c60(300)
        r = compare_signal_dicts("BTCUSDT", rows, {}, {210: sig()})
        self.assertEqual(r["counts"]["boundary_only_backtest"], 1)
        self.assertEqual(r["unexplained_rows"], [])

    def test_direction_diff_unexplained(self):
        rows = c60(300)
        live = {250: {**sig(), "direction": "short"}}
        r = compare_signal_dicts("BTCUSDT", rows, live, {250: sig()})
        self.assertEqual(r["counts"]["direction"], 1)
        self.assertEqual(len(r["unexplained_rows"]), 1)


class ClassifyTests(unittest.TestCase):
    def _trade(self, rows, signal_idx, holding_min, pnl):
        return {"opened_at_ms": rows[signal_idx + 1]["open_time_ms"],
                "holding_minutes": holding_min, "pnl": pnl}

    def test_trade_overlap_cooldown(self):
        rows = c60(400)
        bt = {220: sig(), 230: sig(), 261: sig(), 262: sig()}
        # 220 trade, exit 260 (holding 40h), haar -> 261 cooldown
        # (age 1 < revenge 2), 262 trade; 230 overlap.
        trades = [self._trade(rows, 220, 40 * 60, -1.0),
                  self._trade(rows, 262, 60, 1.0)]
        r = classify_backtest_signals(rows, bt, trades)
        self.assertEqual(r["counts"].get("trade"), 2)
        self.assertEqual(r["counts"].get("overlap_skip"), 1)
        self.assertEqual(r["counts"].get("cooldown_skip"), 1)
        self.assertEqual(r["evaluated_signals"], 3)
        self.assertEqual(r["unexplained"], [])

    def test_missing_trade_unexplained(self):
        rows = c60(400)
        r = classify_backtest_signals(rows, {220: sig()}, [])
        self.assertEqual(len(r["unexplained"]), 1)


class DiagnosticTests(unittest.TestCase):
    def test_month_coin_top5_sums(self):
        rows = []
        for k in range(7):
            rows.append({
                "symbol": "BTCUSDT" if k % 2 else "ETHUSDT",
                "direction": "long",
                "opened_at_ms": START + k * 40 * 24 * HOUR,
                "entry": 100.0, "stop": 98.5, "target": 103.75,
                "exit": 103.75, "exit_reason": "target",
                "pnl": float(k - 2), "gross_pnl": float(k - 2) + 0.1,
                "costs": 0.1, "net_r": (k - 2) / 1.5,
                "gross_r": (k - 2) / 1.5})
        d = net_by_month_coin_top5(rows)
        self.assertEqual(d["trades"], 7)
        self.assertAlmostEqual(
            sum(v["net"] for v in d["by_month"].values()), d["net"])
        self.assertAlmostEqual(
            sum(v["net"] for v in d["by_coin"].values()), d["net"])
        self.assertAlmostEqual(
            d["top5_net"] + d["net_without_top5"], d["net"])
        self.assertEqual(len(d["top5"]), 5)
        self.assertTrue(d["diagnostic_only"])


if __name__ == "__main__":
    unittest.main()
