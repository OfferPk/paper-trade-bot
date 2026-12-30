"""ChatGPT 2026-12-30 01:00: cross-audit finalize v2 validation tests."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.cross_audit_finalize_v2_validation import (  # noqa: E402
    close_once, danger_shadow_observation, reconcile_delayed_ledgers)

ETH = {
    "symbol": "ETHUSDT", "direction": "short", "entry": 1552.03,
    "stop": 1561.1725432797032, "target": 1533.7449134405936,
    "exit": 1533.7449134405936, "outcome": "win", "delayed": True,
    "opened_at": "2026-12-29T19:56:58.933829+05:00",
    "exit_at": "2026-12-29T23:00:00+05:00",
}
AERO = {
    "symbol": "AEROUSDT", "direction": "long", "entry": 0.3794,
    "stop": 0.37220072173702323, "target": 0.39739819565744194,
    "opened_at_pkt": "2026-12-29T15:57:15.491600+05:00",
}


class TestCrossAuditFinalizeV2Validation(unittest.TestCase):
    def test_eth_cohort_daily_one_event_delayed_bucket(self):
        rows = [dict(ETH, ledger="cohort15m", pnl=1.034327),
                dict(ETH, ledger="daily", pnl=2.068654)]
        out = reconcile_delayed_ledgers(rows, as_of="2026-12-30T01:00:00+05:00")
        self.assertEqual(out["independent_events"], 1)
        self.assertEqual(out["ledger_copies_total"], 2)
        ev = out["events"][0]
        self.assertEqual(ev["bucket"], "delayed_signal_research")
        self.assertFalse(ev["in_ordinary_edge"])
        self.assertEqual(out["delayed_closed_wins"], 1)
        self.assertEqual(out["delayed_closed_losses"], 0)
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertFalse(out["gate_change_allowed"])

    def test_open_aero_excluded_and_missing_price_data_gap(self):
        obs = danger_shadow_observation(AERO)
        self.assertEqual(obs["status"], "PENDING")
        self.assertEqual(obs["data_status"], "DATA_GAP")
        self.assertFalse(obs["in_closed_pnl"])
        self.assertIsNone(obs["outcome"])
        obs2 = danger_shadow_observation(
            AERO, price=0.385, price_at="2026-12-30T00:30:00+05:00",
            price_source="mexc", as_of="2026-12-30T01:00:00+05:00")
        self.assertEqual(obs2["status"], "OPEN")

    def test_confirmed_exit_and_close_once_idempotent(self):
        obs = danger_shadow_observation(
            AERO, price=0.398, price_at="2026-12-30T00:30:00+05:00",
            price_source="mexc", as_of="2026-12-30T01:00:00+05:00")
        self.assertEqual(obs["status"], "EXIT_CONFIRMED")
        self.assertEqual(obs["outcome"], "win")
        first = close_once([], "aero-1")
        second = close_once(first["keys"], "aero-1")
        self.assertTrue(first["closed"])
        self.assertFalse(second["closed"])
        self.assertTrue(second["already_closed"])

    def test_core_conflict_unresolved_and_future_rejected(self):
        bad = dict(ETH, ledger="daily", pnl=2.068654, entry=1550.0)
        out = reconcile_delayed_ledgers(
            [dict(ETH, ledger="cohort15m", pnl=1.034327), bad],
            as_of="2026-12-30T01:00:00+05:00")
        # different entry fingerprint -> separate event, never silently merged
        self.assertEqual(out["independent_events"], 2)
        fut = dict(ETH, ledger="cohort15m", pnl=1.034327,
                   exit_at="2026-12-31T00:00:00+05:00")
        out2 = reconcile_delayed_ledgers([fut],
                                         as_of="2026-12-30T01:00:00+05:00")
        self.assertEqual(out2["events"][0]["record_status"], "UNRESOLVED")
        self.assertIn("future_exit_at", out2["events"][0]["issues"])

    def test_costs_exactly_once_and_input_immutable(self):
        row = dict(ETH, ledger="cohort15m", gross_pnl=1.20, costs=0.165673,
                   pnl=1.034327)
        snapshot = copy.deepcopy(row)
        out = reconcile_delayed_ledgers([row],
                                        as_of="2026-12-30T01:00:00+05:00")
        self.assertAlmostEqual(out["events"][0]["net_pnl_once"], 1.034327)
        self.assertEqual(row, snapshot)

    def test_delayed_losses_separate(self):
        lose = dict(ETH, symbol="SOLUSDT", outcome="lose", pnl=-0.5,
                    entry=60.0, exit=61.0)
        out = reconcile_delayed_ledgers(
            [dict(ETH, ledger="cohort15m", pnl=1.034327),
             dict(lose, ledger="cohort15m")],
            as_of="2026-12-30T01:00:00+05:00")
        self.assertEqual(out["delayed_closed_wins"], 1)
        self.assertEqual(out["delayed_closed_losses"], 1)
        self.assertEqual(out["ordinary_edge_events"], 0)


if __name__ == "__main__":
    unittest.main()
