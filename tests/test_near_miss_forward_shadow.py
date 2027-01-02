import json, tempfile, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from paper_trade_bot.near_miss_forward_shadow import (
    build_report, evaluate_forward, write_snapshot)
PKT = timezone(timedelta(hours=5))
START = datetime(2027, 1, 2, 16, 1, 26, tzinfo=PKT)

def cand(direction="short"):
    return {"dedupe_key": "X|15m|short|t", "symbol": "XUSDT",
            "direction": direction, "timeframe_minutes": 15,
            "at_pkt": START.isoformat(), "entry": 100.0,
            "stop": 101.0 if direction == "short" else 99.0,
            "target": 98.0 if direction == "short" else 102.0,
            "volume_ratio": 0.64}

def candle(open_at, o, h, l, c):
    return {"open_time_ms": int(open_at.timestamp() * 1000),
            "open": o, "high": h, "low": l, "close": c}

class NearMissForwardTest(unittest.TestCase):
    def test_target_band_candle_costs_funding(self):
        # Faislay wali candle (16:00) ignore; 16:15 target hit.
        rows = [candle(START.replace(minute=0), 100, 200, 1, 100),
                candle(START.replace(minute=15), 100, 100.5, 97.9, 98.2)]
        r = evaluate_forward(cand(), rows, now=START + timedelta(hours=1))
        self.assertEqual(r["exit_reason"], "target")
        self.assertGreater(r["funding"], 0)
        self.assertAlmostEqual(r["costs"],
                               r["fee"] + r["slippage"] + r["funding"],
                               places=5)
        self.assertGreater(r["net_pnl"], 0)

    def test_same_candle_stop_first(self):
        rows = [candle(START.replace(minute=15), 100, 101.5, 97.5, 100)]
        r = evaluate_forward(cand(), rows, now=START + timedelta(hours=1))
        self.assertEqual(r["exit_reason"], "stop")
        self.assertLess(r["net_pnl"], 0)

    def test_gap_open_stop_worse_than_stop(self):
        rows = [candle(START.replace(minute=15), 102, 103, 101.5, 102.5)]
        r = evaluate_forward(cand(), rows, now=START + timedelta(hours=1))
        self.assertEqual((r["exit_reason"], r["exit"]), ("stop_gap", 102))

    def test_time_stop_24h(self):
        rows = [candle(START.replace(minute=15) + timedelta(minutes=15 * i),
                       100, 100.4, 99.6, 100.1) for i in range(96)]
        r = evaluate_forward(cand(), rows,
                             now=START + timedelta(hours=25))
        self.assertEqual(r["exit_reason"], "time_stop")

    def test_pending_and_data_gap_no_guess(self):
        rows = [candle(START.replace(minute=15), 100, 100.4, 99.6, 100)]
        self.assertEqual(evaluate_forward(
            cand(), rows, now=START + timedelta(hours=1))["halat"],
            "pending")
        self.assertEqual(evaluate_forward(
            cand(), rows, now=START + timedelta(hours=25))["halat"],
            "data_gap")
        late = [candle(START + timedelta(hours=2), 100, 100.4, 99.6, 100)]
        self.assertEqual(evaluate_forward(
            cand(), late, now=START + timedelta(hours=3))["wajah"],
            "coverage_der_se_shuru")

    def test_report_volume_only_and_snapshot_cache(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); (root / "data").mkdir()
            ev = {"kind": "cohort_check", "paper_only": True,
                  "slot_pkt": START.isoformat(),
                  "signal_bar_close_at": START.replace(
                      minute=0, second=0).isoformat(),
                  "at_pkt": START.isoformat(), "symbol": "XUSDT",
                  "timeframe_minutes": 15, "live_price": 100,
                  "candidates": [
                      {"direction": "short", "failed_gates": ["volume"],
                       "entry": 100, "stop": 101, "target": 98,
                       "volume_ratio": 0.64, "rsi": 47},
                      {"direction": "long",
                       "failed_gates": ["volume", "trend"],
                       "entry": 100, "stop": 99, "target": 102,
                       "volume_ratio": 0.64}]}
            (root / "data/six_diary_events.jsonl").write_text(
                json.dumps(ev) + "\n")
            calls = []
            def fetcher(symbol, tf):
                calls.append((symbol, tf))
                return [candle(START.replace(minute=15),
                               100, 100.5, 97.9, 98.2)]
            rep = write_snapshot(root=root, resolve=True,
                                 now=START + timedelta(hours=1),
                                 candle_fetcher=fetcher)
            self.assertEqual(rep["kul"]["candidate"], 1)
            self.assertEqual(rep["kul"]["band"], 1)
            self.assertEqual(rep["kul"]["win"], 1)
            self.assertTrue((root / "docs/library/"
                             "near-miss-forward-shadow.json").exists())
            # Cache: band candidate dobara fetch nahi hota.
            write_snapshot(root=root, resolve=True,
                           now=START + timedelta(hours=2),
                           candle_fetcher=fetcher)
            self.assertEqual(len(calls), 1)
            self.assertIn("sample_chhota", build_report(
                root=root, now=START)["halat"])

if __name__ == "__main__":
    unittest.main()
