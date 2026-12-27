"""Gemini hourly 2026-12-25 03:56 PKT first-signal blocking fix.

Pehla passed signal cost gate par rukay to bot baqi signal try hi
nahi karta tha (03:04-03:30, 49 signal zaya). Agent 1: bug fix,
selection bias nahi — deterministic tartib, gates sakht, skipped
wajah ke saath log. Sirf farzi/shadow paisa.
"""
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from paper_trade_bot.leverage import (new_experiment,
                                      open_first_eligible_signal)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 12, 25, 3, 56, tzinfo=PKT)


def sig(symbol, price=100.0, stop=99.7, target=100.75):
    return {"symbol": symbol, "passed": True, "price": price,
            "stop": stop, "target": target, "checks": {},
            "momentum_5m_pct": 0.3, "volume_ratio_5m": 2.0,
            "stop_distance_pct": (price - stop) / price * 100,
            "candle_open_time_ms": 1, "source": "test"}


class TestFirstEligible(unittest.TestCase):
    def test_skips_cost_gate_blocked_first_opens_next(self):
        exp = new_experiment(CONFIG)
        # BTC jaisa: stop 0.25%, target 0.375% < 5x cost 0.14%
        blocked = sig("BTCUSDT", stop=99.75, target=100.375)
        good = sig("SUIUSDT", stop=99.7, target=100.75)
        opened, skipped = open_first_eligible_signal(
            exp, [blocked, good], CONFIG, now=NOW)
        self.assertTrue(opened)
        self.assertEqual(opened[0]["symbol"], "SUIUSDT")
        self.assertEqual([s["symbol"] for s in skipped], ["BTCUSDT"])
        self.assertTrue(skipped[0]["reasons"])
        self.assertIn("skipped_reasons", exp["signal_log"][0])

    def test_all_blocked_opens_nothing_gates_not_loosened(self):
        exp = new_experiment(CONFIG)
        blocked = sig("BTCUSDT", stop=99.75, target=100.375)
        opened, skipped = open_first_eligible_signal(
            exp, [blocked], CONFIG, now=NOW)
        self.assertEqual(opened, [])
        self.assertEqual(len(skipped), 1)
        for sleeve in exp["sleeves"].values():
            self.assertIsNone(sleeve["open_trade"])

    def test_account_block_stops_trying(self):
        exp = new_experiment(CONFIG)
        for sleeve in exp["sleeves"].values():
            sleeve["open_trade"] = {"symbol": "PUMPUSDT"}
        opened, skipped = open_first_eligible_signal(
            exp, [sig("AAAUSDT"), sig("BBBUSDT")], CONFIG, now=NOW)
        self.assertEqual(opened, [])
        self.assertEqual(len(skipped), 1)  # doosra try nahi hua


if __name__ == "__main__":
    unittest.main()
