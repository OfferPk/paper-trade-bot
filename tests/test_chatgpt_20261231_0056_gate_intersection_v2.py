import copy, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from paper_trade_bot.blocked_80plus_gate_intersection_audit import gate_intersection_audit_v2

def rec(sid, **kw):
    base = {"signal_id": sid, "event_id": "ev-" + sid, "symbol": sid + "USDT",
            "direction": "long", "score": 84.20, "gate_config_hash": "g1",
            "primary_rejection_reason": "macro",
            "all_rejection_reasons": ["macro", "scout_volume"],
            "macro_status": "FAIL", "scout_volume_ratio": 1.20,
            "friction_R": 0.10,
            "signal_timestamp": "2026-12-31T01:02:00+05:00",
            "source_candle_timestamp": "2026-12-31T00:00:00+05:00",
            "counterfactual_status": "PENDING"}
    base.update(kw); return base

class TestV2(unittest.TestCase):
    def test_macro_and_volume_double_fail_counted_once(self):
        out = gate_intersection_audit_v2([rec("qone")])
        self.assertEqual(out["total_unique_80plus_signals"], 1)
        self.assertEqual(out["unique_independent_events"], 1)
        row = out["records"][0]
        self.assertEqual(row["all_rejections"], ["macro", "scout_volume"])
        self.assertEqual(row["primary_rejection"], "macro")
        self.assertEqual(row["volume_ratio"], 1.20)
        self.assertEqual(row["friction_r"], 0.10)
        self.assertEqual(row["gate_config_version"], "g1")

    def test_duplicate_signal_one_event_rerun_idempotent(self):
        a = gate_intersection_audit_v2([rec("a")])
        b = gate_intersection_audit_v2([rec("a"), rec("a")])
        self.assertEqual(a["records"], b["records"])
        self.assertEqual(b["unique_independent_events"], 1)

    def test_config_mismatch(self):
        out = gate_intersection_audit_v2([rec("a"), rec("b", gate_config_hash="g2")])
        self.assertEqual(out["config_status"], "CONFIG_MISMATCH")
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")

    def test_no_fill_and_data_gap_no_pnl(self):
        out = gate_intersection_audit_v2([
            rec("n", counterfactual_status="NO_FILL", hypothetical_pnl=5.0),
            rec("d", counterfactual_status="DATA_GAP", hypothetical_pnl=5.0)])
        self.assertEqual([r["hypothetical_pnl"] for r in out["records"]], [None, None])

    def test_horizons_separate_not_independent_and_future_invalid(self):
        out = gate_intersection_audit_v2([rec("h", counterfactual_status="PENDING",
            horizons={"1H": "RESOLVED", "4H": "PENDING", "24H": "PENDING"})])
        self.assertEqual(out["unique_independent_events"], 1)
        self.assertEqual(out["records"][0]["horizon_status"]["1H"], "RESOLVED")
        bad = gate_intersection_audit_v2([rec("f", source_candle_timestamp="2026-12-31T02:00:00+05:00")])
        self.assertIn("future_candle:f", bad["issues"])
        self.assertEqual(bad["records"][0]["counterfactual_status"], "INVALID")

    def test_immutable_no_execution_insufficient(self):
        rows = [rec("a")]; snap = copy.deepcopy(rows)
        out = gate_intersection_audit_v2(rows)
        self.assertEqual(rows, snap)
        self.assertEqual(out["execution"], "NONE")
        self.assertFalse(out["gate_change_allowed"])
        self.assertEqual(out["qaida_tabdeeli"], "NONE")
        self.assertEqual(out["verdict"], "INSUFFICIENT_DATA")
        self.assertIsNone(out["event_clustering_accuracy"])

if __name__ == "__main__":
    unittest.main()
