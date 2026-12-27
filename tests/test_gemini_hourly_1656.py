"""Gemini hourly 2026-12-25 16:56 diagnostic: overextension tags.

Passive record sirf; hard gate QAIDA-TABDEELI, trade nahi rukti.
"""
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.dream import (
    DreamScore, build_rejected_counterfactual,
    friction_decomposition, overextension_tags)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text())
NOW = datetime(2026, 12, 25, 16, 56,
               tzinfo=timezone(timedelta(hours=5)))


def _score(rsi, ema20):
    return DreamScore(
        symbol="AEROUSDT", kind="scout", price=0.4289,
        regime="trending", total=84.90, eligible=False,
        entry=0.4289, stop=0.4185, target=0.4446,
        atr_value=0.0069,
        friction_breakdown=friction_decomposition(
            0.4289, 0.0104, CONFIG),
        indicators={"rsi": rsi, "ema20_1h": ema20,
                    "dist_24h_high_pct": -1.2},
        reasons=["test"])


class OverextensionTagTests(unittest.TestCase):
    def test_rsi_75_flag_true(self):
        tags = overextension_tags(_score(75.46, 0.4200))
        self.assertTrue(tags["overextended_rsi_flag"])
        self.assertTrue(tags["would_block_overextended"])
        self.assertAlmostEqual(tags["dist_ema20_atr"], 1.2899,
                               places=3)

    def test_counterfactual_mein_tags(self):
        rec = build_rejected_counterfactual(
            _score(55.0, 0.4280), CONFIG, NOW)
        self.assertIsNotNone(rec)
        self.assertFalse(
            rec["overextension"]["would_block_overextended"])
        self.assertEqual(rec["overextension"]["rsi_1h"], 55.0)


if __name__ == "__main__":
    unittest.main()
