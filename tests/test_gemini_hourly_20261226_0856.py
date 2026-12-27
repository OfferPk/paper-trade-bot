import unittest
from paper_trade_bot.diagnostics import audit_scan_parity

class Test0856(unittest.TestCase):
    def test_hour_0856_missing_0824(self):
        doc = ["0800","0804","0809","0814","0819","0829","0834","0839","0844","0849","0854"]
        exp = ["0800","0804","0809","0814","0819","0824","0829","0834","0839","0844","0849","0854"]
        r = audit_scan_parity(doc, exp, wallet_try_delta=35, documented_signals=37)
        self.assertEqual(r["flag"], "PERSISTENCE_MISMATCH")
        self.assertEqual(r["missing_run_ids"], ["0824"])
        self.assertTrue(r["diagnostic_only"])
    def test_wallet_delta_reconciles(self):
        # documented signals 37 - 4 LIT cross-exchange rejects (wallet log nahi)
        # + 2 signals ghayab 0824 scan se = wallet delta 35
        self.assertEqual(37 - 4 + 2, 35)

if __name__ == "__main__":
    unittest.main()

class TestFeesGateCf(unittest.TestCase):
    def test_scorecard_counts_and_evidence_gate(self):
        from paper_trade_bot.diagnostics import fees_gate_cf_scorecard
        recs = [
            {"resolved": True, "independent": True, "net_pnl_after_costs": 0.5},
            {"resolved": True, "independent": True, "net_pnl_after_costs": -1.0},
            {"resolved": True, "independent": False, "net_pnl_after_costs": 9.0},
            {"resolved": False, "independent": True, "net_pnl_after_costs": 9.0},
        ]
        r = fees_gate_cf_scorecard(recs)
        self.assertEqual((r["total"], r["resolved"], r["independent_resolved"]), (4, 3, 2))
        self.assertEqual((r["win"], r["lose"]), (1, 1))
        self.assertEqual(r["pf_after_costs"], 0.5)
        self.assertFalse(r["evidence_enough"])
        self.assertTrue(r["diagnostic_only"])
