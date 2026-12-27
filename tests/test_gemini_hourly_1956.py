"""Gemini hourly 2026-12-25 19:56 diagnostic.

HOME jaisa stop-cap fail coin gates-pass/eligible_skip nahi
kahlayega; resolver health status/seq alag ginay gi. Qaida
(stop 3.5%, friction 0.20R) naram nahi hua.
"""
import json, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from paper_trade_bot.dream import (DreamScore, new_challenge,
    open_first_eligible, resolver_health, trade_level_failed_gates)
ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 12, 25, 19, 57, tzinfo=PKT)

def home():
    return DreamScore(symbol="HOMEUSDT", kind="scout", tier="candidate",
        price=0.0091, regime="trending", total=85.15, eligible=True,
        entry=0.0091, stop=0.0091 * (1 - 0.07692), target=0.0102,
        friction_r=0.039, source="test")

class TestGemini1956(unittest.TestCase):
    def test_stop_cap_trade_level_gate(self):
        self.assertEqual(trade_level_failed_gates(home(), CONFIG),
                         ["stop_cap_3.5pct"])

    def test_home_eligible_skip_nahi_rejected(self):
        ch = new_challenge(CONFIG, created="2026-12-24")
        # Aaj 2 haar: account gate bhi laagu, magar classification
        # trade-level wajah se rejected rahegi, eligible_skip nahi.
        ch["closed_trades"] = [
            {"outcome": "lose", "exit_at": "2026-12-25T07:59:00+05:00",
             "pnl": -0.01},
            {"outcome": "lose", "exit_at": "2026-12-25T12:48:00+05:00",
             "pnl": -0.02}]
        trade, skips = open_first_eligible(ch, [home()], CONFIG, now=NOW)
        self.assertIsNone(trade)
        self.assertEqual(len(skips), 1)
        self.assertFalse(skips[0]["trade_eligible"])
        self.assertFalse(skips[0]["account_blocked"])
        self.assertEqual(skips[0]["classification"],
                         "rejected_counterfactual")
        self.assertIn("3.5", skips[0]["reason"])

    def test_resolver_health_status_seq_alag(self):
        ch = {"rejected_counterfactual_log": [
            {"status": "resolved", "seq_status": "data_gap_retry"},
            {"status": "tracking", "seq_status": "resolved"},
            {"status": "resolved", "seq_status": "resolved"},
            {"status": "tracking"}]}
        h = resolver_health(ch)["rejected_counterfactual_log"]
        self.assertEqual(h["status_resolved"], 2)
        self.assertEqual(h["seq_resolved"], 2)
        self.assertEqual(h["resolved_both"], 1)
        self.assertEqual(h["resolved"], 3)
        self.assertFalse(h["integrity_mismatch"])

if __name__ == "__main__":
    unittest.main()
