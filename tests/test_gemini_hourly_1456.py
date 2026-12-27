"""Gemini Agent 1 2026-12-25 14:56 diagnostic: R-normalized
expectancy + ausat actual risk (jeet/haar alag). Koi qaida nahi badalta."""
import json
import unittest
from pathlib import Path

from paper_trade_bot.dream import challenge_stats

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def _challenge():
    return {
        "account": {"cash": 9.9618, "initial_capital": 10.0,
                    "created": "2026-12-24T13:29:00+00:00"},
        "peak_balance": 10.0, "open_trade": None, "cooldown_until": None,
        "closed_trades": [
            {"outcome": "lose", "pnl": -0.1098, "r_multiple": -1.0,
             "actual_risk": 0.1098},
            {"outcome": "win", "pnl": 0.0513, "r_multiple": 1.1018,
             "actual_risk": 0.0466},
        ],
    }


class Gemini1456Tests(unittest.TestCase):
    def test_r_expectancy_and_avg_risk(self):
        s = challenge_stats(_challenge(), CONFIG)
        self.assertAlmostEqual(s["r_expectancy"], 0.0509, places=4)
        self.assertAlmostEqual(s["avg_actual_risk_usdt"], 0.0782, places=4)
        self.assertAlmostEqual(s["avg_win_actual_risk_usdt"], 0.0466)
        self.assertAlmostEqual(s["avg_loss_actual_risk_usdt"], 0.1098)

    def test_empty_closed_none(self):
        ch = _challenge()
        ch["closed_trades"] = []
        s = challenge_stats(ch, CONFIG)
        self.assertIsNone(s["r_expectancy"])
        self.assertIsNone(s["avg_actual_risk_usdt"])


if __name__ == "__main__":
    unittest.main()
