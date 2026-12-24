"""Gemini hourly 2026-12-24 20:56: capacity-blocked bucket,
score-bucket attribution, exact score display (sirf diagnostic)."""
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path

from paper_trade_bot.dream import (
    DreamScore, block_reasons, build_capacity_blocked_counterfactual,
    build_rejected_counterfactual, score_bucket)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text())
NOW = datetime(2026, 12, 24, 20, 56, tzinfo=timezone.utc)


def make_score(symbol="AEROUSDT", total=92.0, eligible=True, reasons=None):
    return DreamScore(
        symbol=symbol, kind="scout", price=0.3943, regime="trending",
        total=total, layers={"trend": 25, "momentum": 17, "volume": 20,
                             "structure": 15, "volatility": 15},
        layer_max={"trend": 25, "momentum": 20, "volume": 20,
                   "structure": 20, "volatility": 15},
        eligible=eligible, reasons=reasons or [],
        entry=0.3943, stop=0.3863, target=0.4063,
        friction_breakdown={"friction_r": 0.148},
        candle_open_time_ms=1798124400000)


class GeminiHourly2056Test(unittest.TestCase):
    def test_score_buckets(self):
        self.assertEqual(score_bucket(92), "90+")
        self.assertEqual(score_bucket(86), "85-89")
        self.assertEqual(score_bucket(80), "80-84")
        self.assertEqual(score_bucket(79.75), "70-79")

    def test_exact_score_display_not_rounded_to_80(self):
        # XLM 79.75 pehle 80 print hota tha, ginti 19 vs list 21.
        summary = make_score("XLMUSDT", 79.75, eligible=False).summary()
        self.assertIn("score 79.75/100", summary)
        self.assertNotIn("score 80/100", summary)

    def test_capacity_blocked_separate_bucket(self):
        rec = build_capacity_blocked_counterfactual(
            make_score(), CONFIG, NOW, "NEARUSDT")
        self.assertEqual(rec["block_reason"], "capacity_cap")
        self.assertEqual(rec["incumbent_symbol"], "NEARUSDT")
        self.assertEqual(rec["score_bucket"], "90+")
        self.assertEqual(rec["layers"]["trend"], 25)
        self.assertFalse(rec["htf_aligned"])
        # Incumbent khud ya ineligible coin capacity record nahi banta.
        self.assertIsNone(build_capacity_blocked_counterfactual(
            make_score("NEARUSDT"), CONFIG, NOW, "NEARUSDT"))
        self.assertIsNone(build_capacity_blocked_counterfactual(
            make_score(eligible=False), CONFIG, NOW, "NEARUSDT"))

    def test_rejected_tags(self):
        sc = make_score("ETHUSDT", 93.0, eligible=False,
                        reasons=["friction 0.24R hai, hadd 0.2R se zyada — reject"])
        rec = build_rejected_counterfactual(sc, CONFIG, NOW)
        self.assertEqual(rec["score_bucket"], "90+")
        self.assertEqual(rec["block_reasons"], ["friction"])
        self.assertIn("layers", rec)
        self.assertEqual(block_reasons(sc), ["friction"])


if __name__ == "__main__":
    unittest.main()
