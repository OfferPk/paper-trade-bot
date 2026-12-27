"""Gemini hourly 2026-12-25 15:56 diagnostic: friction_band tag.

Gate 0.20R barqarar; sirf passive tag counterfactual record par.
"""
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.dream import (
    DreamScore, build_rejected_counterfactual,
    friction_decomposition)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text())
NOW = datetime(2026, 12, 25, 15, 56,
               tzinfo=timezone(timedelta(hours=5)))


class FrictionBandTagTests(unittest.TestCase):
    def test_counterfactual_mein_band_aur_stop_distance(self):
        score = DreamScore(
            symbol="ETHUSDT", kind="core", price=1600.0,
            regime="trending", total=92.30, eligible=False,
            entry=1600.0, stop=1578.6, target=1632.1,
            friction_r=0.224,
            friction_breakdown=friction_decomposition(
                1600.0, 21.4, CONFIG),
            reasons=["friction reject"])
        rec = build_rejected_counterfactual(score, CONFIG, NOW)
        self.assertIsNotNone(rec)
        self.assertEqual(rec["friction_band"], "F2_above_0.22_0.25")
        self.assertAlmostEqual(rec["stop_distance_pct"], 1.338,
                               places=2)


if __name__ == "__main__":
    unittest.main()
