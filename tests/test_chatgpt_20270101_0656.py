import copy
import unittest

from paper_trade_bot.diagnostics import (
    historical_sweep_aggregation_and_path_equivalence_audit_v1 as audit)

HOUR = 1767225600000  # UTC hour boundary (ms)
Q = 900000


def candles(n=4, symbol="BTCUSDT", start=HOUR):
    return [{"symbol": symbol, "timestamp_ms": start + i * Q,
             "open": 100.0 + i, "high": 105.0 + i, "low": 95.0 + i,
             "close": 102.0 + i, "volume": 10.0 + i,
             "complete": True} for i in range(n)]


def trade(**over):
    base = {"signal_id": "s1", "event_id": "e1",
            "entry_at": "2027-01-01T01:00:00+00:00",
            "exit_at": "2027-01-01T02:00:00+00:00",
            "entry_price": 100.0, "exit_price": 102.0,
            "stop": 98.0, "target": 104.0,
            "rejection_reason": None, "costs": 0.14, "net_r": 0.93}
    base.update(over)
    return base


class SweepAggregationPathEquivalenceTest(unittest.TestCase):
    def run_audit(self, src, old=None, new=None, **kw):
        return audit(src, old if old is not None else [trade()],
                     new if new is not None else [trade()],
                     config_version="v1", **kw)

    def test_complete_hour_aggregates_utc_aligned(self):
        out = self.run_audit(candles())
        self.assertEqual(out["verdict"], "PASS")
        self.assertEqual(len(out["aggregated_60m"]), 1)
        bar = out["aggregated_60m"][0]
        self.assertEqual(bar["timestamp_ms"], HOUR)
        self.assertEqual(bar["timestamp_ms"] % 3600000, 0)
        self.assertEqual((bar["open"], bar["high"], bar["low"],
                          bar["close"], bar["volume"]),
                         (100.0, 108.0, 95.0, 105.0, 46.0))
        self.assertFalse(out["unseen_year_open"])
        self.assertEqual(out["rule_change"], "NONE")

    def test_incomplete_hour_excluded_not_filled(self):
        out = self.run_audit(candles(3))
        self.assertEqual(out["aggregated_60m"], [])
        self.assertEqual(len(out["incomplete_hours_excluded"]), 1)
        self.assertIn("INCOMPLETE_HOUR_EXCLUDED", out["issues"])

    def test_duplicate_candle_detected(self):
        src = candles() + [dict(candles()[0])]
        out = self.run_audit(src)
        self.assertEqual(out["verdict"], "BLOCKED")
        self.assertIn("DUPLICATE_CANDLE", out["issues"])

    def test_missing_interval_not_silently_filled(self):
        src = candles(8)
        del src[5]
        out = self.run_audit(src)
        self.assertIn("MISSING_INTERVAL", out["issues"])
        self.assertEqual(
            out["per_symbol"]["BTCUSDT"]["missing_intervals"], 1)
        # Doosra ghanta adhoora hai, aggregated nahi hua.
        self.assertEqual(len(out["aggregated_60m"]), 1)

    def test_invalid_ohlcv_blocked(self):
        src = candles()
        src[1]["high"] = 90.0  # high < open/close
        out = self.run_audit(src)
        self.assertIn("INVALID_OHLCV", out["issues"])
        self.assertEqual(out["verdict"], "BLOCKED")

    def test_identical_paths_zero_mismatch(self):
        rows = [trade(), trade(signal_id="s2", event_id="e2")]
        out = self.run_audit(candles(), old=rows,
                             new=copy.deepcopy(rows))
        self.assertEqual(out["trade_row_mismatches"], 0)
        self.assertEqual(out["verdict"], "PASS")

    def test_missing_extra_changed_rows_separate(self):
        old = [trade(), trade(signal_id="s2", event_id="e2"),
               trade(signal_id="s3", event_id="e3")]
        new = [trade(net_r=0.50),
               trade(signal_id="s4", event_id="e4")]
        out = self.run_audit(candles(), old=old, new=new)
        self.assertEqual(out["changed_trade_rows"], ["s1"])
        self.assertEqual(out["missing_trade_rows"], ["s2", "s3"])
        self.assertEqual(out["extra_trade_rows"], ["s4"])
        self.assertEqual(out["verdict"], "BLOCKED")
        self.assertFalse(out["unseen_year_open"])

    def test_deterministic_repeat_and_hash_config_guard(self):
        first = self.run_audit(candles())
        second = self.run_audit(candles())
        self.assertEqual(first["output_hash"], second["output_hash"])
        stale = self.run_audit(
            candles(), expected_dataset_hash="0" * 64)
        self.assertIn("DATASET_HASH_CHANGED", stale["issues"])
        self.assertEqual(stale["verdict"], "BLOCKED")
        cfg = audit(candles(), [trade()], [trade()],
                    config_version="v2", expected_config_version="v1")
        self.assertIn("CONFIG_VERSION_CHANGED", cfg["issues"])


if __name__ == "__main__":
    unittest.main()
