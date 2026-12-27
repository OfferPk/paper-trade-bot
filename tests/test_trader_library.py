"""Trader library tests — Chief hukm 2026-12-27 13:21 PKT."""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.reset import entry_checklist
from paper_trade_bot.trader_library import (
    LIBRARY_RULES, evaluate_trader_checklist, library_stats,
    load_library)

PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 12, 27, 14, 0, tzinfo=PKT)
CONFIG = {"reset": {"min_volume_ratio": 3.0, "cost_cap_multiple": 3.0,
                    "revenge_cooldown_minutes": 120,
                    "trader_max_risk_usdt": 6.0}}


def good_signal(**over):
    sig = {"symbol": "BTCUSDT", "strategy": "cohort_15m",
           "timeframe_minutes": 15, "direction": "long",
           "entry": 100.0, "price": 100.0, "stop": 98.0,
           "target": 104.0, "volume_ratio": 3.5,
           "ema50": 99.0, "ema200": 95.0,
           "target_distance_pct": 4.0}
    sig.update(over)
    return sig


class TestTraderLibraryData(unittest.TestCase):
    def test_library_loads_50_with_sources(self):
        data = load_library()
        stats = library_stats(data)
        self.assertEqual(stats["traders"], 50)
        self.assertGreater(stats["cases_with_source"], 0)
        for t in data["traders"]:
            self.assertTrue(t["source"].startswith("http"), t["name"])

    def test_source_lazmi(self):
        bad = {"traders": [{"name": "X", "market": "crypto",
                            "strategy": "s", "risk": "r",
                            "entry_rule": "e", "exit_rule": "x",
                            "case": "not-public", "source": "",
                            "confidence": "low"}]}
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "lib.json"
            p.write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_library(p)

    def test_rules_have_traders(self):
        self.assertEqual(len(LIBRARY_RULES), 9)
        for rule in LIBRARY_RULES:
            self.assertTrue(rule["traders"], rule["rule"])


class TestTraderChecklist(unittest.TestCase):
    def test_good_signal_passes(self):
        out = evaluate_trader_checklist(good_signal(), [], CONFIG,
                                        now=NOW)
        self.assertTrue(out["allowed"], out["hard_fails"])
        self.assertEqual(out["total"], 9)
        self.assertGreaterEqual(out["passed"], 8)

    def test_wrong_side_stop_hard_fail(self):
        out = evaluate_trader_checklist(
            good_signal(stop=101.0), [], CONFIG, now=NOW)
        self.assertFalse(out["allowed"])

    def test_small_rr_hard_fail(self):
        out = evaluate_trader_checklist(
            good_signal(target=101.0, target_distance_pct=1.0),
            [], CONFIG, now=NOW)
        self.assertFalse(out["allowed"])

    def test_big_risk_hard_fail(self):
        out = evaluate_trader_checklist(
            good_signal(stop=90.0, target=120.0,
                        target_distance_pct=20.0),
            [], CONFIG, now=NOW)
        self.assertFalse(out["allowed"])

    def test_trend_against_hard_fail(self):
        out = evaluate_trader_checklist(
            good_signal(ema50=90.0, ema200=95.0), [], CONFIG, now=NOW)
        self.assertFalse(out["allowed"])

    def test_entry_checklist_logs_library(self):
        out = entry_checklist(good_signal(), [], CONFIG, now=NOW)
        self.assertIn("trader_library", out)
        self.assertEqual(out["trader_library"]["total"], 9)
        self.assertTrue(out["allowed"], out["blocks"])

    def test_entry_checklist_blocks_library_hard_fail(self):
        out = entry_checklist(good_signal(stop=101.0), [], CONFIG,
                              now=NOW)
        self.assertFalse(out["allowed"])
        self.assertTrue(any("trader-library" in b
                            for b in out["blocks"]))


if __name__ == "__main__":
    unittest.main()
