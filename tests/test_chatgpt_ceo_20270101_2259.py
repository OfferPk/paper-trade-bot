import copy, unittest
from paper_trade_bot.diagnostics import (
    falling_market_short_outcome_attribution_v1 as fms,
    paper_trade_max_loss_invariant_audit_v1 as mla)

XRP = {"symbol": "XRPUSDT", "skill": "falling_market_short",
       "direction": "short", "entry": 0.7437, "stop": 0.7538026583243796,
       "target": 0.7184433541890509, "exit": 0.7538026583243796,
       "exit_reason": "stop", "gross_pnl": -1.358432, "costs": 0.171535,
       "pnl": -1.529967, "margin": 20.0, "leverage": 5.0,
       "opened_at_pkt": "2026-12-31T21:01:08+05:00",
       "exit_at": "2027-01-01T22:15:00+05:00"}

class TestFallingShort(unittest.TestCase):
    def test_xrp_reconciles_insufficient(self):
        r = fms([XRP])
        self.assertEqual(r["verdict"], "INSUFFICIENT_DATA")
        self.assertEqual(r["mismatches"], [])
        self.assertEqual(r["lose_count"], 1)
        self.assertAlmostEqual(r["records"][0]["net_pnl"], -1.529967)
    def test_duplicate_once_and_other_skill_ignored(self):
        r = fms([XRP, dict(XRP), dict(XRP, skill="other")])
        self.assertEqual(r["event_count"], 1)
        self.assertEqual(r["duplicates_skipped"], 1)
    def test_missing_costs_net_none_not_zero(self):
        r = fms([dict(XRP, costs=None, pnl=None)])
        self.assertIsNone(r["records"][0]["net_pnl"])
        self.assertIsNone(r["records"][0]["outcome"])
    def test_stop_exit_mismatch_flagged_and_input_unchanged(self):
        bad = dict(XRP, exit=0.75); before = copy.deepcopy(bad)
        r = fms([bad])
        self.assertTrue(any(m["kind"] == "stop_exit_price" for m in r["mismatches"]))
        self.assertEqual(bad, before)

class TestMaxLoss(unittest.TestCase):
    PLAN = {"symbol": "XRPUSDT", "direction": "short", "entry": 0.7437,
            "stop": 0.7538026583243796, "margin": 100.0, "leverage": 5.0,
            "estimated_costs": 0.85}
    def test_report_only_without_budget(self):
        r = mla(self.PLAN)
        self.assertEqual(r["verdict"], "REPORT_ONLY_NO_BUDGET")
        self.assertAlmostEqual(r["estimated_gross_loss"], 6.792, places=2)
        self.assertFalse(r["open_position_mutated"])
    def test_over_budget_rejects(self):
        self.assertEqual(mla(self.PLAN, approved_risk_budget=5.0)["verdict"], "REJECT")
    def test_within_budget(self):
        self.assertEqual(mla(self.PLAN, approved_risk_budget=10.0)["verdict"],
                         "WITHIN_APPROVED_BUDGET")
    def test_missing_or_stale_stop_rejects_input_unchanged(self):
        plan = dict(self.PLAN, stop=None); before = copy.deepcopy(plan)
        self.assertEqual(mla(plan)["verdict"], "REJECT")
        self.assertEqual(mla(dict(self.PLAN, stop_stale=True))["verdict"], "REJECT")
        self.assertEqual(plan, before)

if __name__ == "__main__":
    unittest.main()
