import copy, unittest
from src.paper_trade_bot.diagnostics import (
    near_threshold_and_pass_counterfactual_reconciliation_v1 as audit)

def passes():
    return [{"signal_id": s+"-1", "event_id": s+"-e", "symbol": s,
             "timestamp": "2027-01-01T19:01+05:00", "score": sc,
             "counterfactual_entry": 1.0}
            for s, sc in [("TIAUSDT",88.60),("UNIUSDT",90.25),("LITUSDT",80.40)]]
def near():
    return {"symbol":"WUSDT","volume_ratio":1.996,
            "volume_ratio_unrounded":1.996,"required_ratio":2.0,
            "raw_volume":None,"baseline_volume":None,"config_version":"v1"}

class TestNearThresholdPassAudit(unittest.TestCase):
    def test_three_unique_pass_records(self):
        r=audit(passes(),near()); self.assertEqual((r["pass_count"],r["unique_signal_records"]),(3,3)); self.assertEqual(r["verdict"],"RECONCILED")
    def test_pass_not_executed_no_fill(self):
        r=audit(passes(),near())
        self.assertTrue(all(x["execution_status"]=="NOT_EXECUTED" and x["paper_fill"]=="NO_FILL" and x["actual_pnl"]==0 for x in r["pass_records"]))
        self.assertEqual((r["actual_paper_fills"],r["ledger_mutations"]),(0,0))
    def test_wusdt_exact_ratio_fails_no_rounding(self):
        r=audit(passes(),near()); n=r["near_threshold"]
        self.assertEqual((n["gate_result"],n["volume_ratio_exact"],n["difference"]),("FAIL",1.996,0.004))
    def test_incomplete_horizons_pending(self):
        r=audit(passes(),near())
        self.assertTrue(all(h["status"]=="PENDING" and h["hypothetical_net_r"] is None for x in r["pass_records"] for h in x["horizons"].values()))
    def test_duplicate_skipped_once(self):
        rows=passes()+[passes()[0]]; r=audit(rows,near())
        self.assertEqual((r["pass_count"],r["duplicates_skipped"]),(3,1))
    def test_ledger_hash_change_flagged(self):
        r=audit(passes(),near(),{"portfolio":"a"},{"portfolio":"b"})
        self.assertFalse(r["ledger_hashes_equal"]); self.assertEqual(r["verdict"],"UNEXPLAINED_MISMATCH")
    def test_ledger_hash_equal_ok(self):
        r=audit(passes(),near(),{"portfolio":"a"},{"portfolio":"a"})
        self.assertTrue(r["ledger_hashes_equal"]); self.assertEqual(r["verdict"],"RECONCILED")
    def test_input_unchanged_deterministic_no_rule_change(self):
        rows,nt=passes(),near(); before=copy.deepcopy((rows,nt))
        a,b=audit(rows,nt),audit(rows,nt)
        self.assertEqual((rows,nt),before); self.assertEqual(a["audit_hash"],b["audit_hash"]); self.assertEqual(a["rule_change"],"NONE")

if __name__=="__main__":
    unittest.main()
