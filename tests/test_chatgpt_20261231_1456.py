import unittest
from paper_trade_bot.candidate_trace_audit import (
    scout_volume_rejection_quality_reconciliation as audit)

def rec(eid, ratio, status="FILLED", net=0.5, **kw):
    r = {"event_id": eid, "symbol": "AAAUSDT", "regime": "trending",
         "scout_volume_ratio": ratio, "hypothetical_fill_status": status,
         "net_r_1h": net, "net_r_4h": net, "net_r_24h": net,
         "candle_complete": True,
         "signal_timestamp_utc": "2026-12-31T00:00:00Z",
         "outcome_timestamp_utc": "2026-12-31T04:00:00Z"}
    r.update(kw); return r

class ScoutReconciliation(unittest.TestCase):
    def test_bands_and_gate_unchanged(self):
        out = audit([rec("a",0.4),rec("b",0.7),rec("c",1.2),rec("d",1.8),rec("e",2.5)])
        self.assertEqual(out["scout_gate_unchanged"], 2.0)
        self.assertTrue(all(v["independent_events"]==1 for v in out["bands"].values()))
    def test_duplicate_event_once(self):
        out = audit([rec("a",0.4), rec("a",0.4)])
        self.assertEqual((out["unique_events"], out["duplicate_events_skipped"]), (1,1))
    def test_no_fill_and_pending_not_pnl(self):
        out = audit([rec("a",0.4,"NO_FILL",None), rec("b",0.4,"PENDING",None)])
        self.assertEqual((out["no_fill"], out["pending"], out["resolved"]), (1,1,0))
        self.assertIsNone(out["bands"]["very_low_below_0.5x"]["expectancy_net_r_24h"])
    def test_incomplete_and_future_candle_invalid(self):
        out = audit([rec("a",0.4,candle_complete=False),
                     rec("b",0.4,outcome_timestamp_utc="2026-12-30T00:00:00Z")])
        self.assertEqual(out["invalid_candle"], 2)
    def test_cost_double_count_flag_and_missing_none(self):
        out = audit([rec("a",0.4,fees_r=0.1,spread_r=0.02,slippage_r=0.03,total_cost_r=0.30),
                     rec("b",0.4)])
        self.assertEqual(out["cost_double_count_flags"], ["a"])
    def test_insufficient_data_below_30(self):
        out = audit([rec(str(i),0.4) for i in range(5)])
        self.assertEqual(out["bands"]["very_low_below_0.5x"]["verdict"], "INSUFFICIENT_DATA")
    def test_reconciliation_counts(self):
        out = audit([rec("a",0.4),rec("b",2.5,"NO_FILL",None),rec("c",1.2,"PENDING",None)])
        self.assertTrue(out["reconciled"])
        self.assertEqual(out["unique_events"], 3)

if __name__ == "__main__":
    unittest.main()
