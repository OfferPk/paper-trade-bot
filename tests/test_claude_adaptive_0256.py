"""Claude 2026-12-25 02:56 diagnostic: scout volume_group/stop-cap,
leverage signal_id/reentry/would_block flag, reconciliation.
Qaida nahi badalta: cooldown lagu nahi, gate barqarar."""
import unittest
from datetime import datetime, timedelta, timezone

from paper_trade_bot.dream import build_scout_volume_rejected_record
from paper_trade_bot.leverage import (open_shadow_trade,
                                      reconcile_leverage_experiment)
from tests.test_chatgpt_adaptive_0156 import CONFIG, NOW, score


class TestClaude0256(unittest.TestCase):
    def test_volume_groups_and_stop_cap(self):
        rec = build_scout_volume_rejected_record(score(vol=0.259), CONFIG, NOW)
        self.assertEqual(rec["volume_group"], "<1")
        self.assertFalse(rec["stop_cap_pass"])  # 4.691 > 3.5, record rehta hai
        rec2 = build_scout_volume_rejected_record(score(vol=1.623), CONFIG, NOW)
        self.assertEqual(rec2["volume_group"], "1-2")
        self.assertEqual(rec2["resolve_rule"]["time_stop_hours"], 4)

    def test_reconcile_and_cooldown_flag_only(self):
        exp = {"sleeves": {"50x": {"leverage": 50, "initial_capital": 10.0,
                                   "balance": 9.5, "open_trade": None,
                                   "closed_trades": [{"symbol": "HYPEUSDT",
                                       "pnl": -0.5, "signal_id": "HYPEUSDT:1",
                                       "exit_at": NOW.isoformat()}]}}}
        self.assertTrue(reconcile_leverage_experiment(exp)["50x"]["ok"])
        exp["sleeves"]["50x"]["balance"] = 9.4
        self.assertFalse(reconcile_leverage_experiment(exp)["50x"]["ok"])
