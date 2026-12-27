"""ChatGPT 2026-12-26 02:56 suggestions: diagnostic only, qaida tabdeel nahi."""
import unittest

from paper_trade_bot.accounting_audit import (
    cluster_events, fee_attribution, reconcile_account, score_distribution)


class TestAccountingAudit0256(unittest.TestCase):
    def test_reconcile_zero_difference(self):
        trades = [{"net_pnl": 2.0}, {"net_pnl": -1.0}, {"net_pnl": 0.0}]
        r = reconcile_account(10.0, 11.0, trades)
        self.assertTrue(r["reconciled"])
        self.assertEqual((r["closed"], r["wins"], r["losses"]), (3, 1, 1))
        self.assertEqual(r["breakeven"], 1)

    def test_reconcile_reports_exact_difference(self):
        r = reconcile_account(10.0, 10.5, [{"net_pnl": -1.0}])
        self.assertFalse(r["reconciled"])
        self.assertEqual(r["difference"], 1.5)

    def test_same_event_three_accounts_one_independent_event(self):
        trades = [
            {"account_id": a, "trade_id": a + "1", "asset": "AEROUSDT",
             "direction": "long", "event_id": "AERO:ep1", "status": "open"}
            for a in ("50x", "100x", "wallet")]
        c = cluster_events(trades)
        self.assertEqual(c["independent_event_count"], 1)
        self.assertEqual(c["trade_record_count"], 3)
        self.assertEqual(c["multi_account_events"], 1)

    def test_score_distribution_zero_80_plus(self):
        d = score_distribution([76.28, 62.85, 54.6, None],
                               universe_count=160, data_valid_count=4)
        self.assertEqual(d["score_80_plus_count"], 0)
        self.assertEqual(d["scored_count"], 3)
        self.assertEqual(d["missing_feature_count"], 1)
        self.assertEqual(d["score_distribution"]["70-79"], 1)

    def test_fee_attribution_gross_vs_net(self):
        trades = [{"net_pnl": 1.0, "fees": 0.2},
                  {"net_pnl": -0.5, "fees": 0.2}]
        f = fee_attribution(trades)
        self.assertEqual(f["gross_pnl"], 0.9)
        self.assertEqual(f["fees"], 0.4)
        self.assertEqual(f["net_pnl"], 0.5)
        self.assertEqual(f["profit_factor"], 2.0)


if __name__ == "__main__":
    unittest.main()
